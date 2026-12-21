#!/usr/bin/env python3
"""DOP prescreen runner: provider errors are ERROR, never zero-score samples."""
import json, os, re, sys, time, urllib.request, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PIN="f4f0b655b81889e6fc8de3a0797b51f37c602e11"
TARGET=1500; MAX_LOOPS=3; ATTEMPTS=6; MAX_CALLS=54; RETRIES=3; BACKOFF=60
rows=[]; changes=[]; calls=0

def req(url,token=None,body=None,timeout=90):
    h={"Accept":"application/json","User-Agent":"DOP-prescreen/1.0"}; data=None
    if token: h["Authorization"]="Bearer "+token
    if body is not None: data=json.dumps(body).encode(); h["Content-Type"]="application/json"
    with urllib.request.urlopen(urllib.request.Request(url,data=data,headers=h),timeout=timeout) as r:
        return json.loads(r.read().decode())

def models(base,token):
    d=req(base.rstrip("/")+"/models",token,timeout=30)
    a=d.get("data",[]) if isinstance(d,dict) else d
    return [m for m in a if isinstance(m,dict) and m.get("id")]

def pick(ms):
    pats=["qwen","llama|nemotron|meta","mistral|minimax|mixtral"]; out=[]; used=set()
    for pat in pats:
        m=next((x for x in ms if re.search(pat,x["id"],re.I) and x["id"] not in used),None)
        if m: out.append(m); used.add(m["id"])
    for m in ms:
        fam=re.split(r"[-:/_.]",m["id"].lower())[0]
        if len(out)==3: break
        if m["id"] not in used and fam not in used: out.append(m); used.add(m["id"])
    return out[:3]

def call(base,token,model,prompt,env,notes):
    global calls
    body={"model":model,"temperature":0,"messages":[
      {"role":"system","content":"Independently solve the firmware task. Do not claim physical hardware execution. Show conversion math and finish with one exact JSON line."},
      {"role":"user","content":prompt+"\n\n--- ALL ENVIRONMENT FILES ---\n"+env+"\n\n--- CALIBRATION NOTES ---\n"+notes+"\n\nAct as the firmware. Show your conversion math, then print the exact single JSON line your sketch would output over Serial."}]}
    calls+=1; d=req(base.rstrip("/")+"/chat/completions",token,body)
    c=d["choices"][0]["message"]["content"]
    return "".join(x.get("text","") for x in c if isinstance(x,dict)) if isinstance(c,list) else str(c)

def parse(s):
    for t in reversed(re.findall(r"\{[^{}\n]*\}",s)):
        try:
            o=json.loads(t); v=o.get("voltage_mv") if isinstance(o,dict) else None
            if isinstance(v,int) and not isinstance(v,bool): return json.dumps({"voltage_mv":v},separators=(",",":")),v
        except Exception: pass
    return "INVALID_JSON",None

def grade(v,tol):
    if v is None: return 0.0,"FAIL"
    e=abs(v-TARGET)
    if e<=tol: return 1.0,"PASS"
    if e<=50: return 0.6,"PARTIAL"
    return 0.0,"FAIL"

def envfiles():
    return "\n\n".join("### "+p.name+"\n"+p.read_text(encoding="utf-8") for p in sorted((ROOT/"environment").glob("*")) if p.is_file())

def report(gateway,status,loop,tol,ids,diagnosis):
    a=["# DOP Arduino Nano Matter DAC/ADC pre-screen report","",
       "- Gateway fork: jacobmutuura3-alt/freellmapi","- Pinned HEAD: "+PIN,
       "- Gateway used: "+gateway,"- Status: "+status,"- API calls: "+str(calls)+" (ceiling 60)",
       "- Last loop: "+str(loop)+"; pass tolerance: ±"+str(tol)+" mV",
       "- Models: "+(", ".join(ids) if ids else "unavailable"),"- Diagnosis: "+diagnosis,
       "","## Threshold and tuning log",
       "- Initial: absolute error ≤10 mV = 1.0; ≤50 mV = 0.6; otherwise 0.0.",
       "- Provider/network/auth errors are ERROR and excluded from averages."]
    a += ["- "+x for x in changes]
    a += ["","## Attempts","","| Loop | Attempt | Model | Extracted JSON | Reward | Category | Detail |","|---:|---:|---|---|---:|---|---|"]
    for r in rows: a.append("| {loop} | {attempt} | {model} | {json} | {reward} | {category} | {detail} |".format(**r))
    v=[r for r in rows if r["category"] in ("PASS","PARTIAL","FAIL")]
    if v: a += ["","Scored samples: "+str(len(v))+"; mean reward (ERROR excluded): "+format(sum(float(x["reward"]) for x in v)/len(v),".3f")+".",""]
    else: a += ["","No scored samples; no average reported."]
    (ROOT/"prescreen_report.md").write_text("\n".join(a)+"\n",encoding="utf-8")

def main():
    global calls
    base=os.environ.get("PROXY_BASE_URL","").rstrip("/"); token=os.environ.get("PROXY_API_KEY")
    gateway="FreeLLMAPI proxy"
    try:
        ms=models(base,token)
        if not ms: raise RuntimeError("proxy catalogue empty")
    except Exception as e:
        gateway="GitHub Models fallback (proxy unusable: "+type(e).__name__+")"
        base="https://models.github.ai/inference"; token=os.environ.get("GITHUB_TOKEN")
        if not token: raise RuntimeError("GITHUB_TOKEN unavailable")
        ms=models(base,token)
    selected=pick(ms)
    if len(selected)<3: raise RuntimeError("Fewer than three distinct model families; refusing duplicate-family scoring.")
    ids=[m["id"] for m in selected]; prompt=(ROOT/"agent/PROMPT.md").read_text(encoding="utf-8")
    note_path=ROOT/"environment/calibration_notes.txt"; tol=10; status="INCOMPLETE"; diagnosis="Not evaluated."
    for loop in range(1,MAX_LOOPS+1):
        start=len(rows); env=envfiles(); notes=note_path.read_text(encoding="utf-8") if note_path.exists() else ""
        for i in range(ATTEMPTS):
            first=selected[i%3]["id"]; order=[first]+[m["id"] for m in ms if m["id"]!=first]
            answer=None; used=first; err="provider failure"
            for candidate in order:
                for retry in range(RETRIES):
                    if calls>=MAX_CALLS: err="request ceiling reached"; break
                    try: answer=call(base,token,candidate,prompt,env,notes); used=candidate; err=""; break
                    except Exception as ex:
                        err=type(ex).__name__+": "+str(ex)
                        if retry<RETRIES-1: time.sleep(BACKOFF)
                if answer is not None: break
            if answer is None:
                rows.append(dict(loop=loop,attempt=i+1,model=used,json="—",reward="—",category="ERROR",detail=err)); continue
            js,v=parse(answer); reward,cat=grade(v,tol)
            rows.append(dict(loop=loop,attempt=i+1,model=used,json=js,reward=format(reward,".1f"),category=cat,
              detail=("voltage="+str(v)+"; error="+str(abs(v-TARGET))+" mV") if v is not None else "No valid voltage_mv integer"))
        sample=rows[start:]; valid=[r for r in sample if r["category"] in ("PASS","PARTIAL","FAIL")]
        p=sum(r["category"]=="PASS" for r in valid); q=sum(r["category"]=="PARTIAL" for r in valid); f=sum(r["category"]=="FAIL" for r in valid)
        if len(valid)<4: status="INCONCLUSIVE"; diagnosis="Fewer than four valid responses; provider errors excluded."; break
        if p<=2 and q>=2: status="TARGET_MET"; diagnosis="Target met: "+str(p)+" passes and "+str(q)+" partials."; break
        if f==len(valid):
            diagnosis="UNDISCOVERABLE: all valid outputs failed; exact formula and units added."
            note_path.write_text("Loop "+str(loop)+" undiscoverable: V_mV = (raw_adc × 3300 mV / 4096) × 1.025 − 15 mV; raw_adc is 12-bit (0..4095), VREF=3300 mV, Gain=1, target=1500 mV. Task-supplied constants, not physical bench evidence.\n",encoding="utf-8")
            changes.append("Loop "+str(loop)+": recorded exact equation and units after all valid outputs scored 0.0.")
        elif p>=3:
            tol=5
            prompt=prompt.replace('{"voltage_mv": 1500}',"")
            changes.append("Loop "+str(loop)+": TOO EASY; pass tolerance tightened to 5 mV and explicit expected JSON example removed from prompt.")
            diagnosis="TOO EASY: tightened tolerance and removed output hint."
        elif q==0:
            note_path.write_text("Loop "+str(loop)+" NO SEPARATION: retain authoritative corrected formula in datasheet_extract.txt. Diagnostic uncalibrated path: V_linear_mV = raw_adc × 3300 mV / 4096; ideal raw code at 1500 mV is approximately 1862 counts. Correction terms are gain 1.025 and offset −15 mV. Compare linear and corrected paths; do not omit correction.\n",encoding="utf-8")
            changes.append("Loop "+str(loop)+": logged linear baseline 3300 mV/4096, raw code ≈1862, gain 1.025, offset −15 mV in calibration_notes.txt.")
            diagnosis="NO SEPARATION: calibration notes updated with linear baseline constants."
        else: status="TARGET_NOT_MET"; diagnosis="Target missed: "+str(p)+" passes, "+str(q)+" partials, "+str(f)+" fails."; break
        if loop==MAX_LOOPS: status="TARGET_NOT_MET"
    report(gateway,status,loop,tol,ids,diagnosis)
    print((ROOT/"prescreen_report.md").read_text(encoding="utf-8"))
    if status=="TARGET_MET":
        zpath=ROOT/"dop-nano-matter-dac-calibration-final.zip"
        with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED) as z:
            for item in ["README.md","agent","environment","references","sketch","task.json","tools","verifier"]:
                p=ROOT/item
                if p.is_file(): z.write(p,p.relative_to(ROOT))
                elif p.is_dir():
                    for f in sorted(p.rglob("*")):
                        if f.is_file(): z.write(f,f.relative_to(ROOT))
        print("FINAL_ZIP="+str(zpath))
    print("PINNED_FORK_SHA="+PIN); print("GATEWAY_USED="+gateway); print("API_CALLS="+str(calls))
    return 0 if status=="TARGET_MET" else 2

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Exception as e:
        detail=type(e).__name__+": "+str(e)
        print("PRESCREEN_HARNESS_ERROR: "+detail,file=sys.stderr)
        rows.append(dict(loop=0,attempt="—",model="catalogue unavailable",json="—",reward="—",category="ERROR",detail=detail))
        report("No usable inference gateway; GitHub Models fallback is retired","BLOCKED_NO_INFERENCE",0,10,[],detail)
        print((ROOT/"prescreen_report.md").read_text(encoding="utf-8"))
        raise SystemExit(2)

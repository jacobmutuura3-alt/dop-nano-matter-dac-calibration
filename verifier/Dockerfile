FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir requests requests-unixsocket
COPY verifier/test_outputs.py /app/test_outputs.py
ENTRYPOINT ["python", "/app/test_outputs.py"]

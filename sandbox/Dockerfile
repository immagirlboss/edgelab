FROM python:3.11-slim
RUN useradd -m -d /sandbox sandbox && apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY *.onnx benchmark.py race.py streams.py workloads.py sample.jpg /opt/edge/
WORKDIR /sandbox
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1

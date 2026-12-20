FROM python:3.11-slim
RUN useradd -m -d /sandbox sandbox && apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY models/ /opt/edge/models/
COPY assets/sample.jpg /opt/edge/assets/
COPY edgelab/ /opt/edge/edgelab/
ENV PYTHONPATH=/opt/edge
WORKDIR /sandbox
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1

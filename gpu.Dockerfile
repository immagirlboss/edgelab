FROM nvcr.io/nvidia/pytorch:25.06-py3
WORKDIR /app
RUN python -m pip install --no-cache-dir onnxruntime==1.22.1 pillow psutil
COPY *.onnx sample.jpg gpu.py workloads.py streams.py race.py ./
CMD ["python","gpu.py"]

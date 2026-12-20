FROM nvcr.io/nvidia/pytorch:25.06-py3
WORKDIR /app
RUN python -m pip install --no-cache-dir onnxruntime==1.22.1 pillow psutil
COPY models/ models/
COPY assets/sample.jpg assets/
COPY edgelab/ edgelab/
CMD ["python","-m","edgelab.gpu"]

# Validate on an NVIDIA GPU

The [Kaggle notebook](EdgeLab-Kaggle-v3.ipynb) completed four paired trials on a Tesla T4. Reproduce the [saved summary](benchmarks/t4/summary.txt) with `python3 summarize.py < benchmarks/t4/gpu.ndjson`. For a fresh trial, enable Internet and a T4 GPU in Kaggle, run all cells and save gpu.ndjson from the output directory.

Open [EdgeLab.ipynb](EdgeLab.ipynb) in a fresh GPU runtime on [Colab](https://colab.research.google.com/). The notebook includes the Python modules and sample image, downloads and checks the three model files, and exports GPU telemetry. It was syntax checked locally. The Colab variant remains untested. Regenerate it after changes with python3 make_notebook.py.
This target requires a Linux NVIDIA GPU host with Docker and the NVIDIA Container Toolkit. The Mac CPU traces do not establish GPU performance. Cloud providers may charge for compute, disk and network use.

Build and run from the project root on a GPU host. The NVIDIA PyTorch image supplies TensorRT and CUDA. The workload runs without network access.

```sh
nvidia-smi
docker build -f gpu.Dockerfile -t edgelab-trt .
docker run --rm --network none --gpus all edgelab-trt > gpu.ndjson
python3 summarize.py < gpu.ndjson
```

The runner builds one engine per ONNX file, fixes batch size to one, disables TF32 and verifies finite logits, top class agreement and absolute and relative tolerances of 0.002 against ONNX Runtime CPU. It fails before benchmarking on disagreement. GPU samples use resident input and output tensors and synchronize each call. Engine building, image preprocessing and validation copies are outside timing. Import gpu.ndjson into the dashboard. Recalibration changes the arrival rate, so compare the policies within a device.

For a notebook runtime with PyTorch, CUDA and TensorRT 10 already installed, copy only the files in gpu.Dockerfile's COPY instruction, install onnxruntime, Pillow and psutil and run python gpu.py. The runner does not provision resources or upload data.

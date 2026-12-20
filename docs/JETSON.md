# Orin deployment checklist

Target a Jetson Orin with JetPack 6.x, CUDA, TensorRT 10 Python bindings and tegrastats. Hardware validation is pending. Use system Python on the board. The Mac environment and CPU wheels are not part of this deployment.

Copy the repository to the board and run these commands from its root.

```sh
sudo apt-get update
sudo apt-get install python3-numpy python3-pil python3-psutil python3-pycuda
python3 -c "import tensorrt as t, pycuda.driver; print(t.__version__); assert t.__version__.startswith('10.')"
command -v tegrastats
python3 -m unittest tests.test_race
python3 -m edgelab.jetson > jetson.ndjson
grep '"final": true' jetson.ndjson
```

Expect two final records. Copy jetson.ndjson back to the Mac and select **Benchmark → Methodology & data → Import trace**. Keep the original file for the full timeline. Missing fields mean the corresponding tegrastats reading was unavailable. VDD_IN measures input power, not GPU power. Confirm sensor output with tegrastats if readings are absent.

The runner builds an engine locally using the TensorRT ONNX parser and default precision, checks the top class on the original image, then times synchronized GPU execution including transfers. Build time is excluded. No CPU fallback. Run several times under the same power mode and record board, JetPack version and cooling conditions. Calibration is per device. Do not interpret differing offered rates as a fixed-load comparison across devices.

References: [TensorRT execution context](https://docs.nvidia.com/deeplearning/tensorrt/latest/_static/python-api/infer/Core/ExecutionContext.html) and [Jetson validation guide](https://docs.nvidia.com/jetson/archives/r36.4.3/DeveloperGuide/SD/TestPlanValidation.html).

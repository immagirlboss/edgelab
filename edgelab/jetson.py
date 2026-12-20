"""Run on Jetson with JetPack TensorRT 10 and PyCUDA."""
import json
from pathlib import Path
import re
from threading import Thread
import subprocess
import numpy as np
from edgelab.streams import prepare, views
from edgelab.race import compare

ROOT = Path(__file__).resolve().parents[1]


def parse_stats(line):
    fields = {}
    for key, pattern in [('gpu_pct',r'GR3D_FREQ\s+(\d+)%'),
                         ('gpu_c',r'GPU@([\d.]+)C'),
                         ('input_mw',r'VDD_IN\s+(\d+)mW')]:
        match = re.search(pattern,line)
        if match:
            fields[key] = float(match[1])
    return fields


def run():
    import tensorrt as trt
    import pycuda.autoinit
    import pycuda.driver as cuda
    board = Path('/proc/device-tree/model').read_text().strip('\0\n')
    if 'Jetson' not in board:
        raise RuntimeError('Expected Jetson device tree')
    logger = trt.Logger(trt.Logger.WARNING)
    builder = trt.Builder(logger)
    network = builder.create_network(0)
    parser = trt.OnnxParser(network,logger)
    if not parser.parse((ROOT/'models/mobilenet.onnx').read_bytes()):
        raise RuntimeError([str(parser.get_error(i)) for i in range(parser.num_errors)])
    config = builder.create_builder_config()
    config.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE, 512 << 20)
    plan = builder.build_serialized_network(network,config)
    if plan is None:
        raise RuntimeError('TensorRT build failed')
    runtime = trt.Runtime(logger)
    engine = runtime.deserialize_cuda_engine(plan)
    context = engine.create_execution_context()
    inputs = views(prepare((ROOT/'assets/sample.jpg').read_bytes()))
    stream = cuda.Stream()
    buffers = {}
    for n in range(engine.num_io_tensors):
        name = engine.get_tensor_name(n)
        host = cuda.pagelocked_empty(tuple(engine.get_tensor_shape(name)),
                                     trt.nptype(engine.get_tensor_dtype(name)))
        device = cuda.mem_alloc(host.nbytes)
        buffers[name] = host, device
        if not context.set_tensor_address(name,int(device)):
            raise RuntimeError(name)
    x, dx = buffers[network.get_input(0).name]
    y, dy = buffers[network.get_output(0).name]

    def infer(i):
        np.copyto(x,inputs[i]['data'])
        cuda.memcpy_htod_async(dx,x,stream)
        if not context.execute_async_v3(stream.handle):
            raise RuntimeError('GPU execution failed')
        cuda.memcpy_dtoh_async(y,dy,stream)
        stream.synchronize()

    infer(0)
    labels = (ROOT/'models/labels.txt').read_text().splitlines()
    if not np.isfinite(y).all() or labels[int(y.argmax())] != 'military uniform':
        raise RuntimeError('Unexpected MobileNetV2 output for reference image')
    latest = {}
    def read_stats():
        nonlocal latest
        for line in proc.stdout:
            latest = parse_stats(line)
    with subprocess.Popen(['tegrastats','--interval','500'], stdout=subprocess.PIPE,
                          text=True) as proc:
        Thread(target=read_stats,daemon=True).start()
        try:
            for record in compare(infer,board+' / TensorRT '+trt.__version__,
                                  telemetry=lambda: latest):
                print(json.dumps(record),flush=True)
        finally:
            proc.terminate()


if __name__ == '__main__':
    run()

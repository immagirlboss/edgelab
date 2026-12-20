"""TensorRT 10 validation on a CUDA host. No GPU results unless all checks pass."""
import json
import sys
import numpy as np
import torch
import tensorrt as trt
from edgelab.workloads import FILES, NAMES, load, ROOT, prepare
from edgelab.race import compare


class Worker:
    def __init__(self, file, data):
        self.logger = trt.Logger(trt.Logger.WARNING)
        builder = trt.Builder(self.logger)
        net = builder.create_network(0)
        parser = trt.OnnxParser(net, self.logger)
        if not parser.parse((ROOT/'models'/file).read_bytes()):
            raise RuntimeError([str(parser.get_error(i)) for i in range(parser.num_errors)])
        inp = net.get_input(0)
        inp.shape = tuple(data.shape)
        cfg = builder.create_builder_config()
        cfg.clear_flag(trt.BuilderFlag.TF32)
        plan = builder.build_serialized_network(net,cfg)
        if plan is None:
            raise RuntimeError(file)
        self.runtime = trt.Runtime(self.logger)
        self.engine = self.runtime.deserialize_cuda_engine(plan)
        self.ctx = self.engine.create_execution_context()
        # TensorRT sees a raw pointer, so materialize channels-first memory.
        self.x = torch.from_numpy(np.ascontiguousarray(data)).cuda()
        if not self.x.is_contiguous():
            raise RuntimeError("Expected contiguous NCHW input")
        self.y = torch.empty((1,1000),device='cuda',dtype=torch.float32)
        for name,tensor in [(inp.name,self.x),(net.get_output(0).name,self.y)]:
            if tuple(self.engine.get_tensor_shape(name)) != tuple(tensor.shape):
                raise ValueError(name)
            if self.engine.get_tensor_dtype(name) != trt.float32:
                raise TypeError(name)
            if not self.ctx.set_tensor_address(name,tensor.data_ptr()):
                raise RuntimeError(name)

    def infer(self):
        stream = torch.cuda.current_stream()
        if not self.ctx.execute_async_v3(stream.cuda_stream):
            raise RuntimeError('TensorRT execution failed')
        stream.synchronize()


def main():
    if not torch.cuda.is_available():
        raise RuntimeError('Select an NVIDIA GPU runtime')
    feed = prepare((ROOT/'assets/sample.jpg').read_bytes())
    workers = []
    for cpu,file in zip(load(),FILES):
        print("Building", file, file=sys.stderr, flush=True)
        worker = Worker(file,feed['data'])
        worker.infer()
        result = worker.y.cpu().numpy()
        ref = cpu.run(None,feed)[0]
        print("Top classes (GPU, CPU)", result.argmax(), ref.argmax(), "max error", float(np.abs(result-ref).max()), file=sys.stderr)
        np.testing.assert_allclose(result,ref,rtol=.002,atol=.002,equal_nan=False)
        if not np.isfinite(result).all() or result.argmax()!=ref.argmax():
            raise ValueError(file)
        print(file,'passed',result.argmax(),file=sys.stderr)
        workers.append(worker)
    for record in compare(lambda i:workers[i].infer(), torch.cuda.get_device_name()+
                          ' / TensorRT '+trt.__version__, names=NAMES):
        print(json.dumps(record),flush=True)


if __name__=='__main__':
    main()

from pathlib import Path
import numpy as np
import onnxruntime as ort
from edgelab.race import compare
from edgelab.streams import prepare

ROOT = Path(__file__).resolve().parents[1]
NAMES = ('MobileNetV2','ResNet-18','SqueezeNet 1.1')
FILES = ('mobilenet.onnx','resnet18.onnx','squeezenet.onnx')


def load():
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    return [ort.InferenceSession(str(ROOT/'models'/file), options, providers=['CPUExecutionProvider'])
            for file in FILES]


def run(models, feed, **kwargs):
    def infer(i):
        return models[i].run(None,feed)[0]
    for i in range(3):
        output = infer(i)
        if output.shape != (1,1000) or not np.isfinite(output).all():
            raise ValueError(NAMES[i])
    yield from compare(infer,'ONNX Runtime CPU',names=NAMES,**kwargs)

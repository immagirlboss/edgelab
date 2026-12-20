"""Create a self-contained Colab notebook, downloading only public model weights."""
from pathlib import Path
import json
import base64
import hashlib

cells = []
def cell(text, kind='code'):
    record = dict(cell_type=kind, metadata={}, source=text.splitlines(keepends=True))
    if kind=='code':
        record.update(execution_count=None, outputs=[])
    cells.append(record)

cell('''# EdgeLab · NVIDIA GPU validation
Select a GPU runtime in Colab and run all cells in a fresh session. Availability depends on your account. This notebook downloads public model weights and runs inference on a bundled sample. No API keys are needed. Expect three TensorRT builds before the timed comparison. The final cell downloads the measured trace for the local dashboard.''','markdown')
cell('''import torch, subprocess, sys
if not torch.cuda.is_available():
    raise RuntimeError("Choose a GPU runtime before continuing")
print(torch.cuda.get_device_name(), torch.version.cuda)
cuda = torch.version.cuda.split('.')[0]
if cuda not in ('12','13'):
    raise RuntimeError('Expected CUDA 12 or 13')
subprocess.run([sys.executable, '-m','pip','install','-q','onnxruntime','psutil','pillow',f'tensorrt-cu{cuda}>=10.13,<11'],check=True)''')
paths = {'mobilenet.onnx':'mobilenet/model/mobilenetv2-7.onnx',
         'resnet18.onnx':'resnet/model/resnet18-v1-7.onnx',
         'squeezenet.onnx':'squeezenet/model/squeezenet1.1-7.onnx'}
root = Path(__file__).resolve().parents[1]
checks = {name:hashlib.sha256((root/'models'/name).read_bytes()).hexdigest() for name in paths}
cell('''from pathlib import Path
from urllib.request import urlretrieve
import base64, hashlib
paths = '''+repr(paths)+'''
checks = '''+repr(checks)+'''
base = 'https://media.githubusercontent.com/media/onnx/models/main/validated/vision/classification/'
for name, path in paths.items():
    urlretrieve(base+path,name)
    if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=checks[name]:
        raise ValueError(name)
Path('sample.jpg').write_bytes(base64.b64decode('''+repr(base64.b64encode((root/'assets/sample.jpg').read_bytes()).decode())+'''))
print('All three models verified')''')
for name in ['race.py','workloads.py','streams.py','gpu.py','summarize.py']:
    cell('%%writefile '+name+'\n'+(root/'edgelab'/name).read_text()
         .replace('from edgelab.', 'from ')
         .replace('resolve().parents[1]', 'resolve().parent')
         .replace("ROOT/'models'/file", "ROOT/file")
         .replace("ROOT/'assets/sample.jpg'", "ROOT/'sample.jpg'"))
cell('''from google.colab import files
with open('gpu.ndjson','w') as out:
    subprocess.run([sys.executable,'gpu.py'],stdout=out,check=True)
with open('gpu.ndjson') as data:
    subprocess.run([sys.executable,'summarize.py'],stdin=data,check=True)
files.download('gpu.ndjson')''')
for c in cells:
    if c['cell_type']=='code':
        text=''.join(c['source'])
        compile(text.split('\n',1)[1] if text.startswith('%%') else text,'cell','exec')
(root/'notebooks'/'EdgeLab.ipynb').write_text(json.dumps(dict(cells=cells,nbformat=4,nbformat_minor=4,
    metadata=dict(accelerator='GPU',kernelspec=dict(name='python3',display_name='Python 3'))),indent=1))

# Kaggle variant shares the embedded sources and reference image with Colab.
cells[0]['source'] = ['''# EdgeLab · Kaggle GPU benchmark
Select a T4 or newer GPU and enable Internet. Run all cells. The notebook uses one GPU, even on a dual-GPU runtime. No dataset is required. Optionally attach the unzipped model files as a Kaggle dataset to avoid downloading weights. The first run can take several minutes for TensorRT installation and engine builds. The last cell validates all paired runs and saves gpu.ndjson and summary.txt in /kaggle/working.''']
cells[1]['source'] = ['''from pathlib import Path
import os, subprocess, sys, torch
output_dir = Path('/kaggle/working')
work = output_dir / 'edgelab'
work.mkdir(exist_ok=True)
os.chdir(work)
if not torch.cuda.is_available() or torch.cuda.get_device_capability(0) < (7,5):
    raise RuntimeError('Select a T4 or newer GPU in notebook settings and restart the session.')
cuda = torch.version.cuda.split('.')[0]
print(torch.cuda.get_device_name(0), 'CUDA',torch.version.cuda)
if cuda not in ('12','13'):
    raise RuntimeError('Use a CUDA 12 or 13 runtime.')
subprocess.run([sys.executable,'-m','pip','install','-q','onnxruntime','psutil','pillow',
                f'tensorrt-cu{cuda}>=10.13,<11'],check=True)
subprocess.run([sys.executable,'-c','import torch, tensorrt as trt; print("TensorRT",trt.__version__)'],check=True)''']
weights = ''.join(cells[2]['source']).replace('    urlretrieve(base+path,name)', '''    import shutil
    attached = next(Path('/kaggle/input').rglob(name), None)
    if attached:
        shutil.copyfile(attached, name)
        print('Using',attached)
    elif not Path(name).exists() or hashlib.sha256(Path(name).read_bytes()).hexdigest()!=checks[name]:
        print('Downloading',name)
        urlretrieve(base+path,name)''')
weights = weights.split("Path('sample.jpg').write_bytes")[0] + """from matplotlib import get_data_path
sample = Path(get_data_path()) / 'sample_data/grace_hopper.jpg'
expected = 'a8ca6d734765703b09728ab47fe59f473d93ae3967fc24c7c0288c3c7adb7130'
if sample.exists() and hashlib.sha256(sample.read_bytes()).hexdigest() == expected:
    shutil.copyfile(sample,'sample.jpg')
else:
    urlretrieve('https://raw.githubusercontent.com/matplotlib/matplotlib/v3.10.0/lib/matplotlib/mpl-data/sample_data/grace_hopper.jpg','sample.jpg')
if hashlib.sha256(Path('sample.jpg').read_bytes()).hexdigest() != expected:
    raise ValueError('Unexpected sample image')
print('All three models and the sample image verified')
"""
cells[2]['source'] = weights.splitlines(keepends=True)
cells[-1]['source'] = ['''from IPython.display import FileLink, display
import json
os.chdir(work)
trace = work/'trial.ndjson'
print('Building three engines, checking logits, then running four paired trials…', flush=True)
log = output_dir/'gpu-debug.txt'
with log.open('w') as debug:
    with subprocess.Popen([sys.executable,'-u','gpu.py'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace') as proc:
        for line in proc.stdout:
            print(line,end='',flush=True)
            debug.write(line)
        code = proc.wait()
if code:
    raise RuntimeError(f'GPU worker exited with code {code}. See the messages above or {log}')
with trace.open() as data:
    report = subprocess.run([sys.executable,'summarize.py'],stdin=data,stdout=subprocess.PIPE,text=True,check=True).stdout
records = [json.loads(line) for line in trace.read_text().splitlines()]
assert {(s['pair'],s['mode']) for s in records if s['final']} == {(p,m) for p in range(1,5) for m in ('FIFO','Governor')}
report = records[0]['backend']+'\\n'+report
print(report)
trace.replace(output_dir/'gpu.ndjson')
(output_dir/'summary.txt').write_text(report)
os.chdir(output_dir)
for filename in ('gpu.ndjson','summary.txt'):
    display(FileLink(filename))''']
for c in cells:
    source = ''.join(c['source'])
    if source.startswith('%%writefile gpu.py'):
        start = source.index('    for record in compare')
        stop = source.index("\n\nif __name__",start)
        source = source[:start]+'''    trace = (ROOT/'trial.ndjson').open('w')
    for pair in range(4):
        print('Pair', pair+1, 'of 4', file=sys.stderr, flush=True)
        for record in compare(lambda i:workers[i].infer(), torch.cuda.get_device_name()+
                              ' / TensorRT '+trt.__version__, names=NAMES, reverse=bool(pair%2)):
            print(json.dumps(dict(pair=pair+1, **record)),file=trace,flush=True)
    trace.close()
''' + source[stop:]
    if c['cell_type']=='code':
        compile(source.split('\n',1)[1] if source.startswith('%%') else source,'cell','exec')
    c['source']=source.splitlines(keepends=True)
(root/'notebooks'/'EdgeLab-Kaggle-v3.ipynb').write_text(json.dumps(dict(cells=cells,nbformat=4,nbformat_minor=4,
    metadata=dict(accelerator='GPU',kernelspec=dict(name='python3',display_name='Python 3'))),indent=1))

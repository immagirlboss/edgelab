"""Local CPU inference and resource sampling for EdgeLab."""
from edgelab.streams import prepare, views
from edgelab import workloads
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from time import perf_counter, sleep

import numpy as np
import onnxruntime as ort
import psutil
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
options = ort.SessionOptions()
options.intra_op_num_threads = 1
model = ort.InferenceSession(str(ROOT / 'models/mobilenet.onnx'), options,
                             providers=['CPUExecutionProvider'])
extra = [ort.InferenceSession(str(ROOT/'models'/f), options, providers=["CPUExecutionProvider"]) for f in workloads.FILES[1:]]
labels = (ROOT / 'models/labels.txt').read_text().splitlines()
lock = Lock()
assets = {'assets/meimei.jpg':'image/jpeg','benchmarks/mac/isolated.ndjson':'application/x-ndjson',
          'benchmarks/t4/gpu.ndjson':'application/x-ndjson','index.html':'text/html', 'web/style.css':'text/css', 'assets/sample.jpg':'image/jpeg',
          'web/engine.js':'text/javascript', 'web/ui.js':'text/javascript', 'web/live.js':'text/javascript'}


assets.update({f'benchmarks/replays/replay-{n}.ndjson':'application/x-ndjson' for n in (1,4,8)})
assets['web/scheduler.js']='text/javascript'
assets['web/scheduler.css']='text/css'


def measure(feed, budget, seconds=30):
    process = psutil.Process()
    for _ in range(5):
        scores = model.run(None, feed)[0].flatten()
    prob = np.exp(scores-scores.max())
    prob /= prob.sum()
    prediction = labels[int(scores.argmax())]
    process.cpu_percent()
    psutil.cpu_percent()
    start = last = perf_counter()
    times = []
    while last-start < seconds:
        before = perf_counter()
        model.run(None, feed)
        duration = perf_counter()-before
        times.append(duration*1000)
        if budget < 100:
            sleep(duration*(100/budget-1))
        now = perf_counter()
        if now-last >= .5:
            yield dict(seconds=round(now-start,2), cpu=process.cpu_percent(),
                       host=psutil.cpu_percent(), rss=round(process.memory_info().rss/2**20,1),
                       fps=round(len(times)/(now-last),1), count=len(times),
                       p95=round(float(np.percentile(times,95)),2),
                       prediction=prediction, confidence=round(float(prob.max())*100,1),
                       budget=budget)
            last = now
            times.clear()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        name = self.path.split('?')[0][1:] or 'index.html'
        if name not in assets:
            return self.send_error(404)
        data = (ROOT / name).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', assets[name]+'; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if (self.path not in ('/run','/compare') or self.headers.get('X-EdgeLab') != '1'
                or self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}'):
            return self.send_error(403)
        if not lock.acquire(False):
            return self.send_error(409)
        try:
            try:
                length = int(self.headers.get('Content-Length', 0))
                budget = int(self.headers['Budget'] or 100)
                if not 0 <= length <= 8*1024**2 or budget not in (25,50,75,100):
                    raise ValueError()
                feed = prepare(self.rfile.read(length) or (ROOT/'assets/meimei.jpg').read_bytes())
            except (ValueError, OSError, Image.DecompressionBombError):
                return self.send_error(400)
            self.send_response(200)
            self.send_header('Content-Type','application/x-ndjson')
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            if self.path == '/compare':
                records = workloads.run([model, *extra], feed, record=True)
            else:
                records = measure(feed,budget)
            for record in records:
                self.wfile.write((json.dumps(record)+'\n').encode())
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            lock.release()


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv)>1 else 8765
    ThreadingHTTPServer(('127.0.0.1',port), Handler).serve_forever()

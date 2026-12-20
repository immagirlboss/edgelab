"""Capture paired ONNX CPU traces with the same model calibration per pair."""
from edgelab.workloads import ROOT, prepare, load, run
import json

if __name__ == '__main__':
    models = load()
    feed = prepare((ROOT/'assets/meimei.jpg').read_bytes())
    for pressure in (4,1,8):
        records = list(run(models, feed, seconds=5, pressure=pressure, record=True))
        (ROOT/f'benchmarks/replays/replay-{pressure}.ndjson').write_text(''.join(json.dumps(s)+'\n' for s in records))
        print(pressure,[(s['mode'],s['rows']) for s in records if s['final']],flush=True)

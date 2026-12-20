from pathlib import Path
import json, subprocess, sys
out = Path('/kaggle/working')
work = out/'edgelab'
lines = (work/'trial.ndjson').read_text().splitlines()
rows = [json.loads(s) for s in lines if s.lstrip().startswith('{')]
finals = {(r['pair'],r['mode']) for r in rows if r['final']}
assert finals == {(p,m) for p in range(1,5) for m in ('FIFO','Governor')}, finals
clean = ''.join(json.dumps(r)+'\n' for r in rows)
report = subprocess.check_output([sys.executable,str(work/'summarize.py')],input=clean,text=True)
(out/'gpu.ndjson').write_text(clean)
(out/'summary.txt').write_text(rows[0]['backend']+'\n'+report)
print((out/'summary.txt').read_text())

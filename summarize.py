import json
import sys
from statistics import median


def summarize(lines):
    pairs = {}
    for line in lines:
        s = json.loads(line)
        pair = pairs.setdefault(s.get('pair',1),{})
        if s['final']:
            if s['mode'] in pair:
                raise ValueError('Duplicate run')
            pair[s['mode']] = s
    if not pairs:
        raise ValueError('Missing results')
    for pair in pairs.values():
        if set(pair) != {'FIFO','Governor'}:
            raise ValueError('Incomplete pair')
        for run in pair.values():
            for r in run['rows']:
                if r['offered'] != r['completed']+r['missed']+r['skipped']:
                    raise ValueError('Unaccounted jobs')
            if [r['offered'] for r in run['rows']] != [r['offered'] for r in pair['FIFO']['rows']]:
                raise ValueError('Unmatched workload')
    for mode in ['FIFO','Governor']:
        rows = [p[mode]['rows'] for p in pairs.values()]
        print(mode,len(rows),'runs')
        for group in zip(*rows):
            print(group[0]['stream'], 'median p95', median(r['p95_ms'] for r in group if r['p95_ms'] is not None)
                  if any(r['p95_ms'] is not None for r in group) else 'N/A',
                  {k:sum(r[k] for r in group) for k in ['offered','completed','missed','skipped']})


if __name__=='__main__':
    summarize(sys.stdin)

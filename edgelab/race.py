"""Three periodic image streams contend for one nonpreemptible inference worker."""
from time import perf_counter, sleep
from statistics import median
import numpy as np
import psutil


def compare(infer, backend, seconds=10, clock=perf_counter, wait=sleep, telemetry=lambda: {},
            names=("MobileNetV2",)*3, reverse=False, record=False, pressure=4):
    if pressure not in (1, 4, 8):
        raise ValueError("Expected 1, 4 or 8 archive jobs")
    costs = [[],[],[]]
    for n in range(36):
        start = clock()
        infer(n % 3)
        if n >= 6:
            costs[n%3].append(clock()-start)
    baseline = list(map(median,costs))
    # Each period contains one critical frame, one inspection and 1 or 4 archive frames.
    period = sum(baseline)*4/3
    offsets = (0, baseline[0], baseline[0]+baseline[1])
    cycles = max(3, int(seconds/period))
    trace = []
    for n in range(cycles):
        count = pressure if cycles//3 <= n < 2*cycles//3 else 1
        for stream in [0,1]+[2]*count:
            release = n*period + offsets[stream]
            trace.append((release, stream, release+period, len(trace)))
    process = psutil.Process()
    for mode in (['Governor','FIFO'] if reverse else ['FIFO','Governor']):
        rows = [dict(stream=name, offered=0, completed=0, missed=0, skipped=0)
                for name in ('Front','Inspection','Archive')]
        latencies = [[],[],[]]
        events = []
        queue = []
        pos = 0
        estimate = baseline.copy()
        process.cpu_percent()
        start = last = clock()
        while pos < len(trace) or queue:
            now = clock()-start
            while pos < len(trace) and trace[pos][0] <= now:
                job = trace[pos]
                queue.append(job)
                rows[job[1]]['offered'] += 1
                pos += 1
            if not queue:
                wait(max(0, trace[pos][0]-now))
                continue
            if mode == 'Governor':
                queue.sort(key=lambda j:j[1])
            release, stream, deadline, job_id = queue.pop(0)
            if record:
                event = dict(id=job_id, stream=stream, release=release, deadline=deadline,
                             at=now, estimate=estimate[stream], next_front=(int(now/period)+1)*period,
                             queue=[job_id]+[j[3] for j in queue])
                events.append(event)
            row = rows[stream]
            if now >= deadline:
                row['missed'] += 1
                if record:
                    event['action'] = 'Expired'
            elif mode == 'Governor' and stream == 2 and now+1.1*estimate[2] > min(deadline, (int(now/period)+1)*period):
                row['skipped'] += 1
                if record:
                    event['action'] = 'Skipped'
            else:
                before = clock()
                infer(stream)
                finish = clock()
                if record:
                    event.update(begin=before-start, end=finish-start,
                                 action='On time' if finish-start <= deadline else 'Late')
                estimate[stream] = .9*estimate[stream]+.1*(finish-before)
                latencies[stream].append((finish-start-release)*1000)
                row['completed' if finish-start <= deadline else 'missed'] += 1
            done = pos == len(trace) and not queue
            if clock()-last >= .5 or done:
                last = clock()
                chunk = dict(events=events, pressure=pressure, period=period) if record else {}
                events = []
                yield dict(**chunk, models=names, calibration_ms=[round(t*1000,3) for t in baseline], backend=backend, mode=mode, final=done,
                           elapsed=round(last-start,3), period_ms=round(period*1000,3),
                           cycles=cycles, cpu=process.cpu_percent(),
                           rss=round(process.memory_info().rss/2**20,1), **telemetry(),
                           rows=[dict(r,p95_ms=round(float(np.percentile(l,95)),2) if l else None)
                                 for r,l in zip(rows,latencies)])

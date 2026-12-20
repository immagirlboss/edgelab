import unittest
from edgelab.race import compare
from edgelab.jetson import parse_stats


class SchedulerTest(unittest.TestCase):
    def test_accounting(self):
        t = [0.]
        def advance(delta):
            t[0] += max(delta,1e-9)
        a,b = [s for s in compare(lambda i:advance(.01),'fixture',1,
                                  lambda:t[0], advance) if s['final']]
        for x,y in zip(a['rows'],b['rows']):
            self.assertEqual(x['offered'],y['offered'])
            for r in [x,y]:
                self.assertEqual(r['offered'],r['completed']+r['missed']+r['skipped'])
        self.assertGreater(b['rows'][2]['skipped'],0)
        self.assertLess(b['rows'][0]['p95_ms'],a['rows'][0]['p95_ms'])

    def test_stats(self):
        self.assertEqual(parse_stats('GR3D_FREQ 52%@[306,306] GPU@44.5C VDD_IN 7840mW/7800mW'),
                         dict(gpu_pct=52,gpu_c=44.5,input_mw=7840))
        self.assertEqual(parse_stats('RAM 1024/8192MB'),{})

    def test_dispatch_replay(self):
        for pressure in (1,4,8):
            t = [0.]
            def advance(dt):
                t[0] += max(dt,1e-9)
            samples=list(compare(lambda i:advance(.01),'fixture',1,lambda:t[0],advance,
                                 pressure=pressure,record=True))
            for mode in ['FIFO','Governor']:
                events=[e for s in samples if s['mode']==mode for e in s['events']]
                pending={e['id']:e for e in events}
                for e in events:
                    ready=[j for j in pending.values() if j['release']<=e['at']]
                    ready.sort(key=lambda j:(j['stream'] if mode=='Governor' else 0,j['id']))
                    self.assertEqual(e['queue'],[j['id'] for j in ready])
                    self.assertEqual(e['queue'][0],e['id'])
                    pending.pop(e['id'])
                    if e['action']=='Skipped':
                        self.assertEqual((mode,e['stream']),('Governor',2))
                        self.assertGreater(e['at']+1.1*e['estimate'],min(e['next_front'],e['deadline']))

import unittest
from edgelab.workloads import load, run, prepare, ROOT, NAMES


class ModelsTest(unittest.TestCase):
    def test_real_pair(self):
        models = load()
        feed = prepare((ROOT/'assets/sample.jpg').read_bytes())
        results = [s for s in run(models,feed,seconds=.4,reverse=True) if s['final']]
        self.assertEqual([s['mode'] for s in results],['Governor','FIFO'])
        self.assertEqual(results[0]['models'],NAMES)
        self.assertEqual(len(set(m.run(None,feed)[0].tobytes() for m in models)),3)
        for a,b in zip(*[s['rows'] for s in results]):
            self.assertEqual(a['offered'],b['offered'])
            for r in (a,b):
                self.assertEqual(r['offered'],r['completed']+r['missed']+r['skipped'])

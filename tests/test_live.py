import unittest
import server


class LiveTest(unittest.TestCase):
    def test_model_and_monitor(self):
        feed = server.prepare((server.ROOT/'assets/sample.jpg').read_bytes())
        self.assertEqual(next(iter(feed.values())).shape, (1,3,224,224))
        sample = next(server.measure(feed, 50, seconds=.5))
        self.assertEqual(sample['prediction'], 'military uniform')
        for key in ['rss','fps','count','p95']:
            self.assertGreater(sample[key], 0)
        self.assertLessEqual(sample['host'], 100)

    def test_bad_image(self):
        with self.assertRaises(OSError):
            server.prepare(b'invalid')


if __name__ == '__main__':
    unittest.main()

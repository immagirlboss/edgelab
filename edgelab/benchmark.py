import argparse
import json
from edgelab.workloads import load, run, ROOT, prepare


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--pairs', type=int, default=4)
    parser.add_argument('--seconds', type=float, default=10)
    args = parser.parse_args()
    models = load()
    feed = prepare((ROOT/'assets/sample.jpg').read_bytes())
    for pair in range(args.pairs):
        for s in run(models, feed, seconds=args.seconds, reverse=bool(pair%2)):
            print(json.dumps(dict(pair=pair+1, **s)),flush=True)


if __name__ == '__main__':
    main()

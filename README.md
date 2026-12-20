# EdgeLab

EdgeLab compares two ways to schedule three vision models on a single inference worker. When archive traffic spikes, the governor protects front and inspection deadlines by skipping archive jobs that are unlikely to fit.

[**Try the live demo**](https://immagirlboss.github.io/edgelab/) · [Run locally](#run-locally) · [Tesla T4 results](#nvidia-tesla-t4-results) · [Mac results](#mac-results) · [OpenShell setup](sandbox/README.md)

![Scheduler replay showing a front frame moving ahead of an older archive request](docs/scheduler.png)

## Scheduler replay

Open [Scheduler](https://immagirlboss.github.io/edgelab/#scheduler). The 4× Mac recording starts where front #30 overtook archive #29. Click **Next skip** to inspect the time budget or select a job in either lane. Queue ranks are captured immediately before dispatch. Full-run shares measure inference wall time, excluding idle time. They do not measure allocated cores or GPU memory.

The 1×, 4× and 8× options use separate paired Meimei recordings. Run `python -m edgelab.record_replay` to replace them with fresh CPU measurements. In the local app, a new comparison under Benchmark also adds a Local replay for this session. Tesla T4 playback uses all four original paired trials at snapshot resolution. No per-job GPU timestamps were recorded.

## NVIDIA Tesla T4 results

Kaggle ran four paired trials on one T4 with TensorRT 10.16.1.11. All three models matched their ONNX Runtime CPU top class on the reference image and passed the logit tolerance checks.

| Metric | FIFO | Governor |
|---|---:|---:|
| Front latency, median of run p95s | 3.355 ms | 0.935 ms |
| Inspection latency, median of run p95s | 3.975 ms | 1.555 ms |
| Critical misses out of 23,880 | 4,383 | 0 |
| Archive jobs skipped | 0 | 9,504 |
| Archive jobs expired or late | 11,283 | 118 |
| Archive jobs on time | 12,597 | 14,258 |
| Total jobs on time out of 47,760 | 32,094 | 38,138 |

The governor skipped 39.8% of archive requests and still finished 1,661 more archive jobs on time. It met every critical deadline in these trials. Periods ranged from 3.066 to 3.566 ms and matched within each pair. Each device calibrates its own offered load, so these measurements compare policies within a device. TensorRT warned about synchronization overhead on the default CUDA stream. Both policies used that stream.

[GPU trace](benchmarks/t4/gpu.ndjson) · [Summary](benchmarks/t4/summary.txt) · [Validation log](benchmarks/t4/gpu-debug.txt) · [Kaggle notebook](notebooks/EdgeLab-Kaggle-v3.ipynb)

## Mac results

Four pairs on an Apple M2, with FIFO and the governor alternating first position. Each pair used the same synthetic arrival schedule and real ONNX inference. Each policy received 798 critical frames and 798 archive frames across the four pairs.

| Metric | FIFO | Governor |
|---|---:|---:|
| MobileNetV2 front latency, median of run p95s | 88.51 ms | 24.90 ms |
| ResNet-18 inspection latency, median of run p95s | 117.90 ms | 58.69 ms |
| Critical misses, front and inspection | 90 | 5 |
| SqueezeNet archive frames on time | 716 | 627 |
| Archive frames skipped before dispatch | 0 | 164 |
| All frames on time | 1,424 | 1,420 |

**The governor traded 89 on-time archive frames for 85 additional on-time critical frames.** It is useful when critical work is worth more. Hardware load and calibration affect the result. The earlier [overlapping benchmark](benchmarks/archive/results.ndjson) includes other CPU activity and is excluded from the table.

## Run locally

Use Python 3.11, a modern browser and Node 22+ for the JavaScript tests.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

Open [the dashboard](http://127.0.0.1:8765). Switch between the recorded Tesla T4 and Mac M2 trials or choose **Run locally** to compare schedulers with Meimei. Change the input to use your own JPEG or PNG. **Monitor MobileNetV2** shows a single model’s prediction, throughput, CPU and memory. Recorded trials and CLI runs retain the original reference image.

Expand **Methodology & data** to import or export traces. **Simulation** opens the separate four-workload virtual experiment.

![EdgeLab showing recorded T4 results](docs/dashboard.png)

## How dispatch works

```mermaid
flowchart LR
  A[Front • MobileNetV2] --> Q[Timed arrivals]
  B[Inspection • ResNet-18] --> Q
  C[Archive • SqueezeNet] --> Q
  Q --> F[FIFO]
  Q --> G[Priority governor]
  G --> D{Archive job fits?}
  D -->|No| S[Record skip]
  D -->|Yes| W[Shared inference worker]
  G -->|Critical| W
  F --> W
  W --> R[Latency and deadline trace]
  S --> R
  R --> U[Dashboard and paired report]
```

All three models classify the same bundled image. Front and inspection are workload roles. There is no camera capture or robot control. Each policy runs separately, one nonpreemptible job at a time. Each CPU session uses one intra-op thread.

1. Warm up twice per model, then measure ten calls per model. A period is four thirds of the sum of their median costs. Within each period, releases are offset by the preceding models' median costs.
2. Each frame has one period to finish. Archive demand quadruples during the middle third. Queued expirations and late completions count as misses. Response p95 includes queueing and late executions. Skipped and never-started frames have no latency sample.
3. FIFO runs in arrival order. The governor prioritizes front, then inspection. It skips archive work if its estimated duration plus 10% exceeds the time to the next front release or its deadline. Each model updates its own estimate with 10% weight on the latest duration.
4. Process CPU and resident memory are sampled about twice a second. The scheduler is soft real time. These four trials do not establish safety guarantees.

## Reproduce and test

```sh
python -m unittest discover
node tests/test.js
python -m edgelab.benchmark --pairs 4 --seconds 10 > local.ndjson
python -m edgelab.summarize < local.ndjson
python -m edgelab.summarize < benchmarks/mac/isolated.ndjson
```

The [CI workflow](.github/workflows/benchmark.yml) checks accounting and uploads paired CPU traces. It imposes no machine-dependent speed threshold.

## Deployment status

- **Docker** — [Offline sample](benchmarks/sandbox/docker.ndjson) from a non-root container with read-only storage and networking disabled.
- **OpenShell** — [Policy](sandbox/policy.yaml) and [launcher](sandbox/run.sh). With a local Docker-backed gateway and CLI on PATH, run `sh sandbox/run.sh`. It builds the image, uses no automatic providers and requests a disposable sandbox with no configured network grants. [Reproduction steps](sandbox/README.md) and [recorded OpenShell trace](benchmarks/sandbox/openshell.ndjson). On v0.1.12 critical misses fell from 20 to 2 in one pair. The runner checked read-only model access and a writable workspace. Network policy denial was not separately tested.
- **NVIDIA** — [Colab notebook](notebooks/EdgeLab.ipynb) or [Cloud TensorRT](docs/GPU.md) targets three models. The [Orin prototype](docs/JETSON.md) runs three views of MobileNetV2 and samples tegrastats. The T4 run is verified. Jetson hardware testing is pending.

## Assets

Pretrained [MobileNetV2](https://github.com/onnx/models/tree/main/validated/vision/classification/mobilenet), [ResNet-18 v1](https://github.com/onnx/models/tree/main/validated/vision/classification/resnet) and [SqueezeNet 1.1](https://github.com/onnx/models/tree/main/validated/vision/classification/squeezenet) come from the ONNX Model Zoo. [ImageNet labels](https://github.com/pytorch/hub/blob/master/imagenet_classes.txt) come from PyTorch Hub. The U.S. Navy Grace Hopper image comes from Matplotlib sample data.

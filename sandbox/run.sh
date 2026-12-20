#!/bin/sh
set -eu
openshell policy lint sandbox/policy.yaml
docker build -f sandbox/Dockerfile -t edge-inference:local .
openshell sandbox create --from edge-inference:local --no-auto-providers --no-keep --no-tty --policy sandbox/policy.yaml -- sh -ec '
  test ! -w /opt/edge/mobilenet.onnx
  test -w /sandbox
  exec python /opt/edge/benchmark.py --pairs 1
'

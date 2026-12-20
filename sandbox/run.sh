#!/bin/sh
set -eu
openshell policy lint sandbox/policy.yaml
docker build -f sandbox/Dockerfile -t edge-inference:local .
openshell sandbox create --from edge-inference:local --no-auto-providers --no-keep --no-tty --policy sandbox/policy.yaml -- sh -ec '
  test ! -w /opt/edge/models/mobilenet.onnx
  test -w /sandbox
  exec python -m edgelab.benchmark --pairs 1
'

# Reproduce the local OpenShell run

The tested Mac setup used Docker Desktop, OpenShell CLI, gateway and openshell-driver-docker all at v0.1.12. The gateway needs the matching driver on disk. Place the three binaries from the [official release](https://github.com/ai-openshell/openshell/releases/tag/v0.1.12) together on PATH. Run from the repository root with Docker Desktop running. These instructions use a separate local gateway. If an existing gateway occupies port 17670, use that gateway with equivalent Docker settings.

```sh
state=$(mktemp -d)
export XDG_CONFIG_HOME="$state" XDG_STATE_HOME="$state"
export OPENSHELL_LOCAL_TLS_DIR="$state/tls"
openshell-gateway generate-certs --output-dir "$state/tls" --server-san host.openshell.internal
mkdir -p "$state/openshell/gateways/edge/mtls"
cp "$state"/tls/client/tls.* "$state"/tls/ca.crt "$state/openshell/gateways/edge/mtls/"
openshell-gateway --config "$PWD/sandbox/desktop.toml" >"$state/gateway.log" 2>&1 &
gateway_pid=$!
openshell gateway add https://localhost:17670 --local --name edge
```

Wait for `openshell status` to report Connected. The Docker supervisor uses bridge mode to reach the gateway. The workload has a separate network namespace. See [NVIDIA gateway configuration](https://docs.nvidia.com/openshell/v0.1.12/how-it-works/gateways/configuration).

```sh
sh sandbox/run.sh > "$state/run.log" 2>&1
grep '^{"pair"' "$state/run.log" > local-sandbox.ndjson
python3 -m edgelab.summarize < local-sandbox.ndjson
kill -TERM "$gateway_pid"
```

The launcher tests effective permissions on one model and the working directory. It does not individually probe network restrictions. The sandbox is deleted on exit. Keep temporary certificates out of source control.

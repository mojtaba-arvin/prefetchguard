# Self-hosted PrefetchGuard Langflow image

This directory builds an optional Langflow host image with the PrefetchGuard guarded-retriever component installed as a trusted server-side component. It does not publish an image or provision a deployment.

## Build

The base image is pinned to the exact Langflow 1.13.2 digest exercised by the repository's Docker/API acceptance workflow. Build the four local wheels first; the subsequent Docker build installs only from that local wheelhouse and does not contact a Python package registry. The four package versions in the Dockerfile must match `release/versions.json`; `python scripts/release/verify_metadata.py` checks this before a release.

From the repository root:

```sh
mkdir -p deploy/langflow/.work/wheelhouse
python -m pip wheel --no-deps --wheel-dir deploy/langflow/.work/wheelhouse \
  packages/python/prefetchguard_core \
  packages/python/prefetchguard_policy \
  packages/adapters/python/langchain \
  packages/adapters/python/langflow

docker build -f deploy/langflow/Dockerfile -t prefetchguard-langflow:1.13.2 .
```

The wheel-building step may require the Python build backend dependencies declared by the package projects. It does not install Langflow or call an external model/vector provider. The Docker image build itself uses the already-built local wheels.

## Run

Supply a unique superuser password and secret key through the deployment platform's secret manager or environment injection. Do not commit them to this repository or bake them into the image.

```sh
docker volume create prefetchguard-langflow-data

docker run --detach \
  --name prefetchguard-langflow \
  --publish 127.0.0.1:7860:7860 \
  --volume prefetchguard-langflow-data:/app/langflow \
  --env LANGFLOW_SUPERUSER=admin \
  --env LANGFLOW_SUPERUSER_PASSWORD \
  --env LANGFLOW_SECRET_KEY \
  prefetchguard-langflow:1.13.2
```

The container runs as the upstream non-root `user` account. The image defaults keep arbitrary flow-stored custom code disabled, restrict custom component authoring to administrators, disable public custom components, reject API component tweaks, disable signup, and use the server-owned component directory. Authentication secrets are runtime inputs; the image contains no credentials.

Publish the service only behind the deployment's authenticated TLS/reverse-proxy boundary. The example binds to loopback and is not a complete network-security or production deployment configuration.

## Use the component

After the server starts, create or import a flow and connect the actual LangChain retriever handle to **PrefetchGuard Retriever**. Supply the query and a server-owned policy. The component evaluates the local policy and owns the retriever invocation; a preceding visual policy node is not an enforcement boundary.

The component protects only retrieval paths explicitly wired through it. It is not global Langflow middleware and does not intercept direct vector-store calls, other retriever components, arbitrary custom code, or alternate paths. Inventory and review every path that needs governance.

Keep `LANGFLOW_TWEAKS_POLICY=off`; do not expose policy YAML, confidence, resource category, or timeout controls as caller-supplied API tweaks. Keep arbitrary flow-stored custom code disabled and do not execute untrusted flow exports.

## Upgrade and evidence boundary

- Keep the base image digest and all four PrefetchGuard package versions pinned.
- Rebuild and rerun the Docker/API acceptance workflow when changing the Langflow image, adapter, or package versions.
- The CI integration adds synthetic retriever and bypass-probe components only in its test overlay; they are not included in this deployment image.
- Passing CI proves the pinned image and synthetic flow only. It does not qualify every Langflow flow, another Langflow release, an independent operator deployment, or production readiness.
- This repository-owned synthetic acceptance is sufficient for OSS engineering validation of the pinned image and flow; no external operator is required. If a separate live pilot is later pursued, authorization [#130](https://github.com/mojtaba-arvin/prefetchguard/issues/130), environment inventory [#131](https://github.com/mojtaba-arvin/prefetchguard/issues/131), and exact deployment qualification [#193](https://github.com/mojtaba-arvin/prefetchguard/issues/193) apply only to that external environment.

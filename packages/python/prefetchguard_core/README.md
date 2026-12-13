# PrefetchGuard Python core

Framework-neutral candidate decision primitives for predictive prefetch governance.

## Install from PyPI

```sh
python -m pip install prefetchguard-core
```

The core package supports Python 3.10 and later and has no runtime dependencies. It does not import or require LangChain, Langflow, OpenTelemetry, a model runtime, or a network service.

## Development install

From the repository root:

```sh
python -m pip install -e packages/python/prefetchguard_core
python -m pip install jsonschema==4.25.1  # test-only dependency
python -m unittest discover -s packages/python/prefetchguard_core/tests -v
```

See the [PrefetchGuard architecture](https://github.com/mojtaba-arvin/prefetchguard/blob/main/docs/architecture/architecture-rfc.md) for the public contract and package boundaries.

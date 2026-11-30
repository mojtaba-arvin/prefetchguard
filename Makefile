PYTHON ?= python3
TS_DIR := packages/typescript/prefetchguard-core
PY_CORE := packages/python/prefetchguard_core

.PHONY: test schema docs lint python-build typescript check

test:
	$(PYTHON) -m unittest discover -s tests -p "test_*.py" -v

schema:
	$(PYTHON) -m unittest discover -s tests -p "test_decision_schema.py" -v

docs:
	$(PYTHON) scripts/check_doc_links.py

lint:
	ruff check packages/python tests scripts
	ruff format --check packages/python tests scripts

python-build:
	$(PYTHON) -m build --wheel $(PY_CORE)
	$(PYTHON) -m build --wheel packages/python/prefetchguard_policy
	$(PYTHON) -m build --wheel packages/python/prefetchguard_provenance
	$(PYTHON) -m build --wheel packages/python/prefetchguard_privacy

typescript:
	cd $(TS_DIR) && npm ci && npm run build

check: lint test docs python-build typescript

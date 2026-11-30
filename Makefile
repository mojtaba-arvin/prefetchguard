PYTHON ?= python3
TS_DIR := packages/typescript/prefetchguard-core
PY_CORE := packages/python/prefetchguard_core

.PHONY: test schema docs python-build typescript check

test:
	$(PYTHON) -m unittest discover -s tests -p "test_*.py" -v

schema:
	$(PYTHON) -m unittest discover -s tests -p "test_decision_schema.py" -v

docs:
	$(PYTHON) scripts/check_doc_links.py

python-build:
	$(PYTHON) -m build --wheel $(PY_CORE)

typescript:
	cd $(TS_DIR) && npm install --ignore-scripts --no-audit --no-fund && npm run build

check: test docs python-build typescript

PYTHON ?= python3
PY = .venv/bin/python
INPUT ?= web/sample/door.mp4
CONFIG ?= configs/pilot.json
PORT ?= 9000
export INPUT CONFIG PORT
.PHONY: demo setup model analyze api live-demo failure-demo stuck-demo evaluate test portfolio stop clean

demo:
	$(PYTHON) scripts/serve.py demo

setup:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install -r requirements.txt
	@echo "Inference is optional. Review NOTICES.md, then make model to download YOLOX-Tiny (~20 MB, SHA-256 verified)."

model:
	$(PY) -m storeflow.detector

analyze:
	$(PY) -m storeflow.pipeline "$$INPUT" --config "$$CONFIG"

api:
	$(PY) scripts/serve.py api

live-demo:
	$(PY) -m storeflow.live --demo

failure-demo:
	$(PY) -m storeflow.live --demo --failure --duration 125

stuck-demo:
	$(PY) -m storeflow.live --demo --stuck --duration 18 --down 4

evaluate:
	$(PY) -m storeflow.evaluate --fresh

test:
	$(PY) -m pytest -q

portfolio:
	$(PY) -m scripts.portfolio
	$(PY) -m scripts.cards

stop:
	$(PYTHON) scripts/serve.py stop

clean: stop
	$(PYTHON) scripts/serve.py clean

.PHONY: diagnose
DIAG_INPUT ?= web/sample/door.mp4
DIAG_CONFIG ?= configs/door.json
REFERENCE ?= fixtures/door.json
export DIAG_INPUT DIAG_CONFIG REFERENCE
diagnose:
	$(PY) -m storeflow.diagnose "$$DIAG_INPUT" --config "$$DIAG_CONFIG" --baseline 0.45 --reference "$$REFERENCE"

.PHONY: crowd-model crowd
crowd-model:
	$(PY) -m storeflow.detector --detail

crowd:
	$(PY) -m storeflow.pipeline "$$INPUT" --config "$$CONFIG" --crowd

.PHONY: evaluate-crowd
evaluate-crowd:
	$(PY) -m storeflow.benchmark --fresh

.PHONY: steady
steady:
	$(PY) -m storeflow.pipeline "$$INPUT" --config "$$CONFIG" --steady

.PHONY: guard evaluate-guard
guard:
	$(PY) -m storeflow.pipeline "$$INPUT" --config "$$CONFIG" --guard

evaluate-guard:
	$(PY) -m storeflow.guard_benchmark

.PHONY: evaluate-lane
evaluate-lane: evaluate-guard
	$(PY) -m storeflow.lane_benchmark

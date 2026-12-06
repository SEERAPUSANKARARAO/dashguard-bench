PY ?= python3
RUN ?= runs/demo

.PHONY: install test demo console dataset dataset-hard docker-build docker-demo clean

install:
	$(PY) -m pip install -e ".[models,demo,web,dev]"

test:
	$(PY) -m pytest -q

# Fast end-to-end check: a tiny dataset, all validators, mutation testing, no-API baselines,
# a MOCK model run (clearly labelled mock, never used for reported results) and the report.
demo:
	$(PY) -m dashguard build --out $(RUN) --smoke
	$(PY) -m dashguard mutation --out $(RUN)
	$(PY) -m dashguard baselines --out $(RUN)
	$(PY) -m dashguard eval --out $(RUN) --provider mock --model mock-vlm
	$(PY) -m dashguard report --out $(RUN)
	@echo "Open $(RUN)/report/index.html"

# The DashGuard Console: local, read-only web app over runs/ (http://127.0.0.1:8765).
console:
	$(PY) -m dashguard serve --runs runs

# Full benchmark dataset (deterministic for the default seed).
dataset:
	$(PY) -m dashguard build --out runs/full
	$(PY) -m dashguard mutation --out runs/full
	$(PY) -m dashguard review-sheet --out runs/full --n 60

# Hard tier (second frozen dataset: subtler faults, denser dashboards; the standard tier is untouched).
dataset-hard:
	$(PY) -m dashguard build --out runs/hard --tier hard
	$(PY) -m dashguard mutation --out runs/hard
	$(PY) -m dashguard review-sheet --out runs/hard --n 40

docker-build:
	docker build -t dashguard .

docker-demo: docker-build
	mkdir -p runs
	docker run --rm --user "$$(id -u):$$(id -g)" -v $(PWD)/runs:/app/runs dashguard

clean:
	rm -rf runs/demo

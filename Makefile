.PHONY: all quick test scenarios taranto phase6 phase7-quick phase7-full

all:
	python run_all.py

quick:
	python run_all.py --quick

test:
	python -m pytest -q tests/

taranto:
	python scripts/run_taranto.py

scenarios:
	python scripts/run_scenarios.py --quick

phase6:
	python scripts/run_phase6_validation.py

phase7-quick:
	python scripts/run_phase7_experiments.py --quick --workers 8

phase7-full:
	python scripts/run_phase7_experiments.py --full --workers 10

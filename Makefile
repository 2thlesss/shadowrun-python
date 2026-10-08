.PHONY: run test

run:
	PYTHONPATH=src python3 -m shadowrun_ai_dm

test:
	PYTHONPATH=src python3 -m unittest discover -s tests

ifeq ($(OS),Windows_NT)
PYTHON ?= python
VENV_PY := .venv/Scripts/python.exe
else
PYTHON ?= python3
VENV_PY := .venv/bin/python
endif

.PHONY: install extract samples test eval schema

install: .venv/.installed

# pip output goes to stderr so extract only prints JSON
.venv/.installed: requirements.txt requirements-dev.txt
	@$(PYTHON) -m venv .venv 1>&2
	@$(VENV_PY) -m pip install -q -r requirements-dev.txt 1>&2
	@$(VENV_PY) -c "open('.venv/.installed', 'w').close()"

extract: install
	@$(VENV_PY) -m co_extract "$(FILE)"

samples: install
	@$(VENV_PY) -m co_extract samples --out outputs

test: install
	@$(VENV_PY) -m pytest -q

eval: install
	@$(VENV_PY) -m evals.run

schema: install
	@$(VENV_PY) -m co_extract.models

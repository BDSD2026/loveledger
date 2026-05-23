.PHONY: install test dev frontend demo clean smoke

install:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -e ".[dev]"
	.venv/bin/pip install hiero-sdk-python
	cd frontend && npm install

test:
	.venv/bin/pytest -v

smoke:
	.venv/bin/python scripts/smoke_mirror.py
	.venv/bin/python scripts/smoke_send_hbar.py
	.venv/bin/python scripts/smoke_hcs.py
	.venv/bin/python scripts/smoke_nft.py

dev:
	.venv/bin/uvicorn backend.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

demo:
	docker compose up --build

clean:
	rm -rf .venv frontend/node_modules frontend/dist *.db .pytest_cache

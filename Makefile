.PHONY: install run live test lint docker-build docker-run

install:
	python3 -m pip install -r requirements-dev.txt

run:
	python3 -m app.cli serve --host 0.0.0.0 --port $${PORT:-8080} --reload

live:
	python3 -m app.cli live --speed 4 --scenario garage_fire

test:
	python3 -m pytest -v

lint:
	python3 -m ruff check app tests scripts

docker-build:
	docker build -t flytbase-drone-security-agent:latest .

docker-run:
	docker compose up --build

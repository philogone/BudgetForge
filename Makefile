.PHONY: up down build test seed logs
up:
	docker compose up --build -d
down:
	docker compose down
build:
	docker compose build
test:
	docker compose -f docker-compose.test.yml run --rm --build tests
seed:
	docker compose exec backend python -m app.seed
logs:
	docker compose logs -f

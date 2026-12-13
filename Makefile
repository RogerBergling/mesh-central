PYTHON ?= python3
ENV_FILE ?= .env
COMPOSE ?= docker compose --env-file $(ENV_FILE)

.PHONY: config validate up down logs ps

config:
	$(PYTHON) scripts/configure.py --env-file $(ENV_FILE)

validate:
	$(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) scripts/validate_deployment.py --env-file $(ENV_FILE)

up: config
	$(COMPOSE) config --quiet
	$(COMPOSE) up -d

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=200 meshcentral

ps:
	$(COMPOSE) ps

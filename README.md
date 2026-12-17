# AirEuskadi

How polluted is the air in each Basque town?

AirEuskadi is a web application that brings together open air pollution data of the Basque
Autonomous Community and shows it on a 3D map by municipality: the more pollution, the taller and
brighter the hexagonal column. It is a class project.

It brings together:

- **Declared industrial emissions** (kg per year) of each facility, from the Basque E-PRTR register.
- **Measured air quality** (µg/m³) at each monitoring station, compared with the WHO 2021 guidelines.
- **Regional trend 1990-2024** by pollutant and sector, from the Basque emissions inventory.

The unit of the map is the municipality (INE code). Districts and the three historical territories
add up their municipalities. The page is in Basque; Spanish and English can be chosen with its
buttons or with `?lang=es|en`.

It is published at <https://aireuskadi.eus>.

## Requirements

- **Docker with Compose**: all that is needed to run it.
- Only to work on the code without containers: **Node.js 22.18 or later** (the web page and the air
  quality service) and **[uv](https://docs.astral.sh/uv/)** (the Python services; Python 3.12 or later).

## Run it locally

```sh
cp .env.example .env    # then set your own passwords and a JWT_SECRET (see below)
docker compose --profile worker up -d --build
```

That starts everything: PostgreSQL, Redis, the services, the gateway with the web page, the logs and
metrics (Loki, Alloy, Prometheus, Grafana) and the scheduler, which loads the data in its first
minute (boundaries, E-PRTR register, the last 48 hours of measurements and the inventory) and keeps it
up to date. The page and the API (`/api/v1/`) are on <http://127.0.0.1:8080> (`GATEWAY_PORT` of `.env`).

The database passwords go inside a URL, so use letters, digits, `-` and `_` only. One way to make
each password, and the `JWT_SECRET` (at least 32 characters), is:

```sh
openssl rand -base64 24 | tr '+/' '-_' | tr -d '='    # a password
openssl rand -base64 48 | tr '+/' '-_' | tr -d '='    # JWT_SECRET
```

### Variables of `.env`

`.env.example` has them all. The required ones have no default in the compose; change every `change-me`.

| Variable | What it is for | Required |
| --- | --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | The database and its owner | Yes |
| `POSTGRES_READER_USER`, `POSTGRES_READER_PASSWORD` | Read-only role of the emissions and air quality services | Yes |
| `POSTGRES_AUTH_USER`, `POSTGRES_AUTH_PASSWORD` | Role of the auth service, which reads the accounts | Yes |
| `JWT_SECRET` | Signs the logins; at least 32 characters | Yes |
| `DATABASE_URL` | The database for the Python code and the tests outside the containers | Only without containers |
| `POSTGRES_PORT` | Port of PostgreSQL on this machine | No (5432) |
| `GATEWAY_PORT` | Port of the page and the API on this machine | No (8080) |
| `GRAFANA_ADMIN_USER` | Account of the site that is the full admin of Grafana | No (`admin`) |
| `GRAFANA_ADMIN_PASSWORD` | Grafana asks for one, but nobody logs in with it | No |

### External services

The data comes from Open Data Euskadi and GeoEuskadi (see [Credits](#credits)), which need no key. The
questions to a language model are optional: each person types their own key in the page, never in `.env`.

### More or less

An admin account, for the panel at <http://127.0.0.1:8080/admin> (the accounts and Grafana; log in at
`/user`; name it like `GRAFANA_ADMIN_USER` of `.env`). Accounts made at `/user/signup` are never admins:
an admin is made here, or by another admin in the panel:

```sh
docker compose run --rm --entrypoint aireuskadi-admin db-init add <name>
docker compose run --rm --entrypoint aireuskadi-admin db-init promote <name>
```

Without the scheduler, and the loads one by one when you want them (the boundaries first):

```sh
docker compose up -d --build
docker compose run --rm --build ingestion-worker boundaries
docker compose run --rm --build ingestion-worker eprtr --year 2023
docker compose run --rm --build ingestion-worker measurements --hours 48
docker compose run --rm --build ingestion-worker inventory
```

Without the logs and metrics (about 500 MB of memory less), and without the scheduler:

```sh
docker compose up -d --build api-gateway insight-service logouts
```

To work on the web page, with the stack running (it reloads on every change, on
<http://localhost:5173>): `cd web-client && npm ci && npm run dev`. The page on port 8080 is the
compiled one: `docker compose up -d --build api-gateway` shows the changes there.

To work on the Python code without containers (put the owner password in `DATABASE_URL` of `.env` too):

```sh
uv sync --all-packages
uv run --env-file .env aireuskadi-db-init
uv run --env-file .env python -m ingestion_worker.main boundaries
```

Anyone can sign up at <http://127.0.0.1:8080/user> and ask a language model about the data, with
their own key (Groq, OpenRouter, Gemini, Mistral, Ollama, OpenAI): the key stays in the tab and is
never kept.

To stop it all: `docker compose --profile '*' down` (add `-v` to delete the data too).

## Try the API (local only)

The browser and any client only talk to the gateway. Locally it also serves the whole
OpenAPI 3 description, which is never published on the public site:

- Swagger UI: <http://127.0.0.1:8080/docs>
- OpenAPI JSON: <http://127.0.0.1:8080/openapi.json>
- Health: <http://127.0.0.1:8080/health>

A few calls (once the data is loaded, see above):

    curl -s http://127.0.0.1:8080/api/v1/pollutants
    curl -s http://127.0.0.1:8080/api/v1/facilities/years
    curl -s "http://127.0.0.1:8080/api/v1/units?level=municipality&pollutant=NOX&year=2023"
    curl -s http://127.0.0.1:8080/api/v1/units/48020          # one municipality (INE code)
    curl -s "http://127.0.0.1:8080/api/v1/stations/latest?pollutant=NO2"

Most of the API is public on purpose. Only the questions to the language model
(`/api/v1/units/{code}/insight`, `/api/v1/insights/{topic}`, `/api/v1/llm/models`) need a
login: without it they answer `401 Log in to ask.` The admin panel (`/admin`) sends you to
the login without a session, and answers 404 to an account that is not an admin.

The login is a JWT (HS256, signed with `JWT_SECRET`) that auth-service puts in an
HttpOnly cookie, not in an `Authorization` header, so Swagger shows no "Authorize"
button. To try a protected route, log in at <http://127.0.0.1:8080/user> in the same
browser and call it from `/docs`: the cookie goes with it. These routes also take your
own LLM key in the `X-LLM-Key` header (Swagger asks for it). The token can be seen in the
browser's developer tools (Application › Cookies in Chrome, Storage › Cookies in Firefox).

## Code and services

- `services/`: our services, one folder each, with their tests.
- `packages/`: the Python code that the services share: `db` (models, migrations, accounts), `http`
  (errors and request log) and `logger` (JSON logs).
- `web-client/`: the web page.

| Service | Language | Role |
| --- | --- | --- |
| api-gateway | Python, FastAPI | Only entry: web page, /api/v1, cache, rate limit |
| emissions-service | Python, FastAPI | Municipalities, facilities, inventory |
| air-quality-service | Node.js, TypeScript, Fastify | Stations and measurements |
| auth-service | Python, FastAPI | Login, sign-up, admin panel (JWT in a cookie) |
| insight-service | Python, FastAPI, LangChain | Questions to the language model |
| ingestion-worker / scheduler | Python | Loads the open data |
| web-client | TypeScript, Vite, deck.gl | The map page, served by the gateway |
| postgres (PostGIS), redis | | Data, cache and logouts |
| loki, alloy, prometheus, grafana | | Logs and metrics |

## Tests

    uv sync --all-packages && uv run --env-file .env pytest -q   # Python
    cd services/air-quality-service && npm ci && npm test        # Node.js service
    cd web-client && npm ci && npm test                          # web page

The tests that use the database run only with `DATABASE_URL` set (the database up);
without it they are skipped.

## Deployment

<https://aireuskadi.eus> runs on an arm64 virtual machine of Oracle Cloud, with Docker Compose
([docker-compose.prod.yml](docker-compose.prod.yml)). The machine publishes no port: the visits come in
through a Cloudflare tunnel, which only reaches the gateway.

The code goes `dev` -> `pro` -> `main`, and each of those two steps is a pull request:

1. The work is done on `dev`, and CI checks it.
2. The label `promote` on the pull request from `dev` to `pro` publishes the images in the GitHub
   Container Registry (`ghcr.io`, tag `pro`) and merges it.
3. Every five minutes a systemd timer of the machine ([deploy/](deploy/)) looks at `pro`; if there is
   something new, it pulls the images (all but the database one, which is changed by hand), runs the
   migrations and restarts what changed.
4. The merge of `pro` into `main` creates the version tag and the GitHub release.

## Credits

The data is open and published under
[Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). The Basque
Government (Eusko Jaurlaritza) asks to cite the source and not to alter the meaning of the data, see
its [legal notice](https://opendata.euskadi.eus/general/-/informacion-legal-opendata/).

| Source | Content |
| --- | --- |
| [Basque E-PRTR register](https://opendata.euskadi.eus/catalogo/-/registro-de-emisiones-y-transferencias-de-contaminantes-del-2023-prtr/), Open Data Euskadi | Emissions to air by facility and year |
| [Open Data Euskadi, air quality](https://opendata.euskadi.eus/) | Hourly measurements by station |
| Basque emissions inventory 1990-2024, Open Data Euskadi | Annual totals by pollutant and sector |
| [GeoEuskadi](https://www.geo.euskadi.eus/), Basque Government | Municipality, district and territory boundaries (simplified for the web map) |
| WHO global air quality guidelines 2021 | Reference values |

The Grafana stack (Loki, Alloy, Prometheus and Grafana, in `observability/` and the compose) was
set up assisted by Claude.

Licence: MIT. See [LICENSE](LICENSE).

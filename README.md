# Mesh Central Remote Support

Deployment configuration for a self-hosted [MeshCentral](https://github.com/Ylianst/MeshCentral) remote-support server. MeshCentral provides the web administration interface, Linux agent, device inventory, terminal/desktop sessions, access controls, and auditing. This repository provides a reviewed deployment baseline around the upstream application.

## What is included

- Docker Compose using `ghcr.io/rogerbergling/mesh-central:1.3.2`
- Separate agent-only and administration listeners
- Safe loopback-only host bindings by default
- `.env.example` and a validated MeshCentral configuration generator
- Required MFA, password policy, login throttling, and enrollment rate limiting
- Automatic encrypted backups and persistent volumes
- HAProxy SNI reference fragments for sharing one public IP address
- Mirrored, anonymously pullable GHCR image
- Deployment, security, backup, recovery, and Linux-enrollment documentation

## How HTTPS on port 443 works

Only one public IP address is required. The existing proxy separates services using the hostname in the TLS ClientHello, called **SNI**.

```text
Linux agent → mesh-central.bergling.net:443 → existing TLS/SNI proxy
                                      → 127.0.0.1:9443 MeshCentral agent-only listener

Admin workstation (LAN/VPN) → mesh-central.bergling.net:8443 → private admin listener
```

### Agent connection

The MeshAgent makes an outbound TLS connection to the advertised public endpoint. The customer normally needs no inbound port forwarding. The generated agent configuration points to `mesh-central.bergling.net:443`.

### Proxy routing

The SNI-aware proxy routes `mesh-central.bergling.net` to MeshCentral's agent-only backend without terminating agent TLS:

```text
mesh-central.bergling.net:443  → 127.0.0.1:9443  MeshCentral agent-only
ssh.bergling.net:443 → existing SSH-over-TLS route
other names:443     → existing HTTPS routes
```

The reference fragments in `deploy/haproxy/` are examples to merge into the existing reviewed configuration. The agent route must remain TCP/TLS passthrough.

### Private administration

The public agent-only listener does not serve the normal MeshCentral login page. Administration is available only on the separate private listener, normally `https://mesh-central.bergling.net:8443` through split-horizon DNS, a LAN address, or a VPN.

Do not port-forward `8443` from the internet. `web.bergling.internal` can be added with a separately reviewed internal DNS/TLS proxy.

### Multiple admin hostnames

MeshCentral checks the browser `Origin` header when opening its WebSocket. A reverse-proxied admin URL such as `https://web.bergling.internal:8031/` must be listed in `MESHCENTRAL_ALLOWED_ORIGINS`:

```env
MESHCENTRAL_ALLOWED_ORIGINS=mesh-central.bergling.net,web.bergling.internal,localhost,127.0.0.1
```

Rules:

- Use hostnames, not URLs.
- Do not include a scheme, port, or path.
- Port `8031` does not need to be listed; MeshCentral compares only the origin hostname.
- Use an explicit list. Do not set `allowedOrigin` to `true` or use a wildcard.

The proxy for `web.bergling.internal:8031` must forward the original `Host` and `Origin` headers, WebSocket upgrade headers, and the usual `X-Forwarded-*` headers to the private admin backend. Then regenerate and recreate:

```sh
python3 scripts/configure.py
docker compose up -d --force-recreate
```

Without an `allowedOrigin` entry, MeshCentral accepts the page but closes the control WebSocket with `Invalid origin in HTTP request`.

### Remote sessions

The administrator signs in to MeshCentral through the private listener. MeshCentral authenticates the administrator, applies device-group permissions, and relays the authorized terminal or desktop session to the already-connected agent. The admin browser does not connect directly to the customer's machine.

## Ports

| Purpose | Container port | Safe default host binding | Advertised address |
| --- | --- | --- | --- |
| MeshCentral agents | `9443` | `127.0.0.1:9443` | `mesh-central.bergling.net:443` |
| MeshCentral admin UI | `8443` | `127.0.0.1:8443` | Private `mesh-central.bergling.net:8443` |
| HTTP certificate challenge | `8080` | `127.0.0.1:8080` | `mesh-central.bergling.net:80` |

## Host versus container

The Python scripts run on the **Docker host**, not inside the MeshCentral container. The official container only contains MeshCentral and receives the generated configuration through a read-only bind mount.

```text
/opt/mesh-central/                     Docker host
├── .env                               host-only settings and secrets
├── compose.yaml                       host-side service definition
├── scripts/configure.py               host-side config generator
├── scripts/validate_deployment.py     host-side preflight checks
└── deploy/meshcentral/config.json     generated file mounted into container

/opt/meshcentral/                      MeshCentral container
├── meshcentral-data/config.json       read-only mount from the host
└── meshcentral-data/, files/, backups/...  Docker volumes
```

The container does not run `configure.py`, does not need Python, and does not receive `.env`. If you deploy through Portainer, a remote Docker host, or CI/CD, the generated `config.json` must exist on that Docker host before Compose starts.

## Quick start

Prerequisites on the Docker host: Docker with Compose v2 and Python 3.10+.

```sh
cp .env.example .env
chmod 600 .env
# Edit .env: set a real Let's Encrypt email and a random backup password
# of at least 32 characters. Keep LETSENCRYPT_PRODUCTION=false for testing.
python3 scripts/configure.py
python3 scripts/validate_deployment.py
docker compose --env-file .env config
docker compose --env-file .env up -d
docker compose --env-file .env logs -f meshcentral
```

Do **not** run `docker compose up` before generating `config.json`. Docker creates a missing bind-mount source as a directory, which breaks MeshCentral startup. Use `make up` to run configuration first.

After changing values used by `configure.py` in `.env`, regenerate the configuration and recreate the container:

```sh
python3 scripts/configure.py
docker compose --env-file .env up -d --force-recreate
```

## Configuration startup troubleshooting

### `config.json` is a directory

If the logs show:

```text
cp: can't create '/opt/meshcentral/meshcentral-data/config.json/config.json.template': Read-only file system
ERROR: Unable to parse /opt/meshcentral/meshcentral-data/config.json.
```

Docker started before the host configuration file existed and created:

```text
deploy/meshcentral/config.json/
```

Stop the restart loop and replace the directory with the generated file. This does **not** delete MeshCentral volumes:

```sh
cd /opt/mesh-central
docker compose down

test -d deploy/meshcentral/config.json && rm -rf deploy/meshcentral/config.json

test -f .env || cp .env.example .env
# Edit .env before continuing.

python3 scripts/configure.py
python3 scripts/validate_deployment.py
file deploy/meshcentral/config.json
```

The last command must report JSON data, not a directory. Then start normally:

```sh
docker compose up -d
docker compose logs -f meshcentral
```

Do not use `docker compose down -v`; the `-v` option deletes persistent MeshCentral data volumes.

Read these before starting the container on the live gateway:

- [Deployment](docs/deployment.md)
- [One public IP and port 443](docs/single-public-ip.md)
- [Security model](docs/security-model.md)
- [Operations and recovery](docs/operations.md)

Useful commands:

```sh
make config       # Generate deploy/meshcentral/config.json from .env
make validate     # Run tests and deployment validation
make logs         # Follow MeshCentral logs
make down         # Stop without deleting volumes
```

## GHCR image

Compose expects:

```text
ghcr.io/rogerbergling/mesh-central:1.3.2
```

The image is mirrored from `ghcr.io/ylianst/meshcentral` by the **Mirror MeshCentral image to GHCR** workflow. Release `1.3.2` is published and anonymously pullable:

- `ghcr.io/rogerbergling/mesh-central:1.3.2`
- Digest: `sha256:a2eb6d93a415dac0d1e69f1d6f20dd4ace46b99de75d584559ed9cf223d51113`

Run the workflow again with a new reviewed version when upgrading.

## Repository layout

- `compose.yaml` — MeshCentral service, listeners, health check, and volumes
- `.env.example` — safe configuration starting point
- `deploy/haproxy/` — SNI and ACME proxy fragments
- `scripts/configure.py` — generates MeshCentral configuration from `.env`
- `scripts/validate_deployment.py` — validates configuration and reports exposure warnings
- `docs/` — deployment, networking, security, and operations guides
- `tests/` — standard-library validation tests

## Status

The deployment files are implemented and statically validated. Docker is not installed in the development environment, so the container has not been started or integration-tested against the live gateway. The existing HAProxy/sslh configuration has not been changed.

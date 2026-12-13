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

### Remote sessions

The administrator signs in to MeshCentral through the private listener. MeshCentral authenticates the administrator, applies device-group permissions, and relays the authorized terminal or desktop session to the already-connected agent. The admin browser does not connect directly to the customer's machine.

## Ports

| Purpose | Container port | Safe default host binding | Advertised address |
| --- | --- | --- | --- |
| MeshCentral agents | `9443` | `127.0.0.1:9443` | `mesh-central.bergling.net:443` |
| MeshCentral admin UI | `8443` | `127.0.0.1:8443` | Private `mesh-central.bergling.net:8443` |
| HTTP certificate challenge | `8080` | `127.0.0.1:8080` | `mesh-central.bergling.net:80` |

## Quick start

Prerequisites: Docker with Compose v2 and Python 3.10+.

```sh
cp .env.example .env
# Set a real Let's Encrypt email and a random backup password of at least 32 characters.
python3 scripts/configure.py
python3 scripts/validate_deployment.py
docker compose --env-file .env config
docker compose --env-file .env up -d
```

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

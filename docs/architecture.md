# Architecture

## Current direction

The project deploys upstream MeshCentral as a maintained remote-support application. MeshCentral provides the support agent, browser administration interface, device groups, terminal/desktop sessions, permissions, and auditing.

## Listeners

MeshCentral is configured with separate listeners:

| Purpose | Container port | Safe default host publication | Advertised address |
| --- | --- | --- | --- |
| Agent-only | `9443` | `127.0.0.1:9443` | `mesh-central.bergling.net:443` |
| Administration | `8443` | `127.0.0.1:8443` | `mesh-central.bergling.net:8443` or an explicitly configured private alias |
| HTTP certificate challenge | `8080` | `127.0.0.1:8080` | `mesh-central.bergling.net:80` |

The agent-only listener does not serve the normal administrator login page. The main listener accepts browser and agent traffic, so its host publication and firewall policy must remain private. The advertised ports tell newly installed agents and browsers which external addresses to use; they are separate from the loopback backend ports.

## Existing proxy

The intended public flow is:

```text
Linux agent → mesh-central.bergling.net:443 → existing TLS routing → 127.0.0.1:9443
```

The exact `sslh`/HAProxy configuration has not been supplied. This repository therefore does not modify it or claim that public agent routing is complete. The expected integration is TCP/TLS passthrough to MeshCentral's agent-only listener, not routing to the admin listener.

For `web.bergling.internal` or other admin aliases, configure internal DNS and a TLS virtual host separately. Certificate names, Host handling, WebSocket forwarding, and allowed origins must be tested together. Do not solve a certificate mismatch by disabling verification permanently.

## Data

Named volumes retain MeshCentral configuration/certificates, user files, backups, recordings, and optional web customisations. The generated `config.json` contains the encrypted-backup password and is excluded from Git. Container updates are performed by changing the image version, not through MeshCentral's built-in updater.

## GHCR mirror

Compose references `ghcr.io/rogerbergling/mesh-central:1.3.2`. The **Mirror MeshCentral image to GHCR** workflow copies that release from `ghcr.io/ylianst/meshcentral` to the repository owner's GHCR namespace, using the current repository name as the package name. The image is published and anonymously pullable, with digest `sha256:a2eb6d93a415dac0d1e69f1d6f20dd4ace46b99de75d584559ed9cf223d51113`. No registry password is stored in this repository; the workflow uses its scoped `GITHUB_TOKEN`.

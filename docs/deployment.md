# Deployment

## Before you start

This bundle is designed for an existing `sslh`/HAProxy gateway. **The actual proxy configuration has not been provided or changed.** The default published ports are loopback-only so that starting the container does not accidentally expose MeshCentral.

Prerequisites:

- Docker Engine with Compose v2
- Python 3.10+
- A DNS record for `mesh-central.bergling.net`
- A planned TCP/TLS route from public `mesh-central.bergling.net:443` to the agent-only backend
- A private administration access plan

Do not map the administration backend to a public interface. Do not start a second public listener on port 443 without reconciling it with the existing gateway.

## 1. Configure

```sh
cp .env.example .env
chmod 600 .env
```

Edit `.env`:

- Set `LETSENCRYPT_EMAIL` to a real address.
- Replace `MESHCENTRAL_BACKUP_PASSWORD` with a random value of at least 32 characters. Store it in your password manager.
- Leave `LETSENCRYPT_PRODUCTION=false` until DNS and challenge routing have been verified.
- Keep `MESHCENTRAL_NEW_ACCOUNTS=true` only for the initial administrator bootstrap.

Generate and validate the configuration:

```sh
python3 scripts/configure.py
python3 scripts/validate_deployment.py
docker compose --env-file .env config
```

The generated `deploy/meshcentral/config.json` contains the backup password and is excluded from Git.

## 2. Integrate the existing proxy

The intended backend mapping is:

| Public/private route | Backend | Notes |
| --- | --- | --- |
| `mesh-central.bergling.net:443` | `127.0.0.1:9443` | Agent-only TLS listener; TCP/TLS passthrough |
| `mesh-central.bergling.net:80` challenge path | `127.0.0.1:8080` | Only if using MeshCentral's HTTP challenge handling |
| Private admin address | `127.0.0.1:8443` or restricted LAN binding | Never expose publicly |

The exact HAProxy/sslh changes require your current configuration. Preserve existing SSH and HTTPS routes. Do not guess where in the chain SNI inspection or TLS termination occurs. See [single-public-ip.md](single-public-ip.md) and `deploy/haproxy/meshcentral.cfg.example` for reference fragments, not a replacement proxy configuration.

For direct LAN administration without a reverse proxy, set `ADMIN_BIND` to the server's specific LAN address and use `https://mesh-central.bergling.net:8443` with split-horizon DNS resolving that name to the LAN address. Restrict the port with a firewall to support-staff networks.

Using `web.bergling.internal` requires a separate internal DNS/certificate/proxy configuration. It is not silently substituted for the configured public certificate name.

Every admin hostname passed through a reverse proxy must also be listed in:

```env
MESHCENTRAL_ALLOWED_ORIGINS=mesh-central.bergling.net,web.bergling.internal,localhost,127.0.0.1
```

These are origin hostnames only—no scheme, port, or path. The proxy must preserve the external `Host` and `Origin` headers and forward WebSocket upgrades. An unlisted hostname produces `Invalid origin in HTTP request` after login.

## 3. Start and bootstrap

```sh
docker compose --env-file .env up -d
docker compose --env-file .env ps
docker compose --env-file .env logs --tail=200 meshcentral
```

For initial access while `ADMIN_BIND=127.0.0.1`, create an SSH tunnel from your admin workstation:

```sh
ssh -N -L 8443:127.0.0.1:8443 USER@SERVER
```

Then open `https://localhost:8443`. During bootstrap, a certificate-name mismatch is expected when using `localhost` instead of the configured DNS name; use the properly named LAN/proxy URL for ongoing administration rather than disabling verification permanently.

Create the administrator account and configure its second factor immediately. MeshCentral then presents its authenticated administration interface.

Then:

1. Set `MESHCENTRAL_NEW_ACCOUNTS=false` in `.env`.
2. Run `python3 scripts/configure.py`.
3. Recreate the service with `docker compose --env-file .env up -d --force-recreate` so both the generated file and bootstrap environment setting are refreshed.
4. Create individual support-staff accounts and assign device-group permissions.

## 4. Certificate production rollout

After confirming the HTTP challenge route and public DNS:

1. Set `LETSENCRYPT_PRODUCTION=true`.
2. Regenerate `config.json`.
3. Recreate the container with `docker compose --env-file .env up -d --force-recreate`.
4. Verify certificate issuance in the logs.
5. Confirm the agent-only public endpoint does not return the administrator login interface.

Do not repeatedly switch between staging and production while troubleshooting; certificate authorities apply rate limits.

## 5. Enroll a Linux device

1. Create a device group for the customer or site.
2. Review the support-staff permissions assigned to that group.
3. Use MeshCentral's **Add Agent** workflow and select Linux.
4. Deliver the generated installer through an approved channel.
5. Have the device owner authorize installation. System service installation normally requires root even though remote operations can be restricted afterward.
6. Confirm the device appears in the intended group and reports the expected hostname/platform.
7. Test terminal access and auditing with a non-production device first.

Agent installers contain enrollment/configuration material. Treat download links and invitation codes according to your enrollment policy.

## Updating

Pin `MESHCENTRAL_IMAGE` to a reviewed release. To update, change the version, regenerate/validate configuration, pull the new image, and recreate the container. Do not use MeshCentral's built-in updater inside a container.

Always back up and review upstream release notes before updating.

# One public IP address

MeshCentral can share your existing public IP address and port 443 with SSH and other HTTPS services. The routing key is the DNS hostname in the TLS ClientHello (SNI), not a second IP address.

## Intended traffic flow

```text
Internet
  │
  ├─ mesh-central.bergling.net:443
  │    └─ existing TLS/SNI-aware proxy → 127.0.0.1:9443 (MeshCentral agent-only)
  │
  ├─ ssh.bergling.net:443
  │    └─ existing SSH-over-TLS route (unchanged)
  │
  └─ other HTTPS names
       └─ existing web routes (unchanged)

Private admin workstation
  └─ mesh-central.bergling.net:8443 through LAN/split DNS
       └─ MeshCentral admin listener, never port-forwarded from the internet
```

MeshCentral terminates agent TLS itself in this design. The public HAProxy route must therefore be **TCP/TLS passthrough**, not HTTPS termination and re-encryption.

## Configure DNS

- Public DNS: `mesh-central.bergling.net` points to your one public IP.
- Existing names such as `ssh.bergling.net` remain unchanged.
- For direct private admin access, internal DNS can resolve `mesh-central.bergling.net` to the server's LAN address. This keeps the URL and certificate name aligned while remote agents continue using the public address.
- `web.bergling.internal` can be added later with a proper internal certificate/proxy configuration. It is not required for the base setup.

## Configure the service

Follow [deployment.md](deployment.md). The safe defaults publish only loopback backends:

- Agent: `127.0.0.1:9443`, advertised to agents as `mesh-central.bergling.net:443`
- Admin: `127.0.0.1:8443`
- HTTP challenge: `127.0.0.1:8080`, advertised as port `80`

For direct LAN admin access, change `ADMIN_BIND` from `127.0.0.1` to the server's **specific LAN IP**. Do not use a public address, do not port-forward `8443`, and add firewall rules allowing only support-staff networks. Keep the advertised admin port as `8443` unless you deliberately change the private URL.

## Merge proxy fragments

Reference fragments are in [`deploy/haproxy/meshcentral.cfg.example`](../deploy/haproxy/meshcentral.cfg.example). They provide:

- An SNI ACL for `mesh-central.bergling.net`
- A TCP backend to `127.0.0.1:9443`
- An optional HTTP-01 challenge route to `127.0.0.1:8080`
- No public admin route

They are not a complete configuration. Merge them only after reviewing the existing HAProxy/sslh chain. If HAProxy is containerized, `127.0.0.1` refers to the HAProxy container and must be replaced with an appropriate Docker service/network address.

## Verify routing

After the configuration has been reviewed and applied:

1. Check MeshCentral health locally with the Compose health status.
2. Confirm the agent backend presents a TLS service for `mesh-central.bergling.net` on `127.0.0.1:9443`.
3. Confirm public `mesh-central.bergling.net:443` reaches the agent-only listener.
4. Confirm the public agent endpoint does **not** expose the normal administrator login page.
5. Confirm existing SSH and HTTPS virtual hosts still work.
6. Confirm the admin interface works only from the intended LAN/VPN path.
7. Download a fresh Linux agent from the private admin UI and verify that its generated configuration targets `mesh-central.bergling.net:443`.

If the current chain terminates TLS before HAProxy can inspect SNI, stop and revise the proxy design rather than disabling certificate checks.

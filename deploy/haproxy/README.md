# HAProxy integration reference

`meshcentral.cfg.example` contains **fragments, not a deployable HAProxy configuration**. They show the intended SNI and ACME routing for a host that already serves multiple protocols on one public IP address.

Before using them:

1. Provide and review the current HAProxy/sslh configuration.
2. Identify the frontend that actually sees the TLS ClientHello. SNI rules will not work after TLS has already been terminated.
3. Preserve the existing SSH, web, default, and fallback routes.
4. Replace loopback backend addresses if HAProxy does not run on the Docker host network.
5. Validate the resulting configuration with HAProxy before reloading it.

The admin listener is intentionally absent from the public fragment. Do not add a public route to port `8443`.

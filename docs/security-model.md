# Security model

This repository is a deployment baseline, not a completed security assessment. Review the current MeshCentral documentation and test the configuration before enrolling production devices.

## Exposure boundaries

- Only the agent-only listener is intended for public proxying.
- The administration listener must remain on loopback, a trusted LAN address, or behind a VPN/private reverse proxy.
- A private DNS name is not access control. Enforce restrictions with host bindings, firewall rules, and proxy ACLs.
- Keep `MESHCENTRAL_ALLOWED_ORIGINS` as an explicit hostname allowlist. Do not use wildcard origin acceptance to work around reverse-proxy configuration errors.
- Do not publish Intel AMT/MPS ports unless that feature is deliberately configured. The generated configuration disables MPS.

## Accounts and authorization

- The generated domain configuration requires a second factor and sets password complexity requirements.
- Initial account creation is enabled only for bootstrap in `.env.example`. Set `MESHCENTRAL_NEW_ACCOUNTS=false`, regenerate the configuration, and restart after creating the administrator.
- Create separate support-staff accounts. Do not share the initial administrator account.
- Grant access through device groups using least privilege. Review terminal, desktop, file, and device-sharing permissions independently.
- Enable and review activity/authentication logs. Session recording is not enabled by default because it has additional privacy and retention implications.

## Enrollment and client privileges

- Create device groups deliberately and protect agent installers/invitation material as enrollment credentials.
- Use per-customer or per-site device groups where appropriate.
- Remove or revoke access for decommissioned devices and departing staff promptly.
- A user-mode agent cannot repair protected operating-system state. Unattended boot-time services and system-level repairs normally require privileged installation; document device-owner authorization for that access.

## TLS and proxying

- Agent and browser traffic must use valid, verified TLS endpoints in production.
- The generated Let's Encrypt configuration defaults to staging to avoid accidental production issuance before DNS/proxy validation. Switch to production deliberately.
- Preserve the distinction between agent and admin backends when adding HAProxy/sslh rules.
- Do not disable SSH host-key verification or TLS certificate verification to make a failing integration appear to work.

## Secrets and backups

- `.env` and generated `deploy/meshcentral/config.json` are excluded from Git.
- The backup password protects MeshCentral's automatic backup archives. Store a copy in an approved password manager or secret store.
- Named volumes contain sensitive server keys and device data. Restrict host access and include them in the backup/restore plan.
- Test restoration before relying on the deployment for customer support.

## Remaining review items

- Actual HAProxy/sslh configuration and source-IP behavior
- Internal admin DNS, certificate, Host-header, WebSocket, and origin behavior
- Firewall rules for every published listener
- Support-staff roles, customer/device-group separation, and consent policy
- Session-recording policy, retention, and customer notification if recording is enabled

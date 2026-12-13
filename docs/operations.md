# Operations

## Routine checks

```sh
docker compose --env-file .env ps
docker compose --env-file .env logs --tail=200 meshcentral
```

Confirm the container remains healthy, review authentication events, and check that only intended agent traffic reaches the public backend.

## Backups

The generated configuration enables automatic encrypted backups every 24 hours and retains 14 days in the `meshcentral-backups` volume. The archive password is `MESHCENTRAL_BACKUP_PASSWORD` from `.env`; keep a separate copy in an approved secret store.

The `meshcentral-data` volume is especially important because it contains server configuration and certificates. Back up all relevant volumes, not only the automatic archive:

- `meshcentral-data`
- `meshcentral-files`
- `meshcentral-backups`
- `meshcentral-recordings` if session recording is enabled
- `meshcentral-web` if web customisations are installed

Use your Docker volume backup procedure and store an encrypted copy off the server. Do not back up a live database or volume without understanding MeshCentral's consistency requirements; use its supported backup workflow.

## Restore test

Perform restore tests on a separate instance without production DNS or public agent access:

1. Deploy the same MeshCentral image version used for the backup.
2. Restore the supported backup and required volumes.
3. Restore the generated configuration and backup secret securely.
4. Start the isolated instance.
5. Verify administrator access, device inventory, groups, and audit history.
6. Document any additional steps needed for agent reconnection.

Do not point test agents at a restored production server unintentionally.

## Revocation and offboarding

- Remove a departing staff member's account and review active sessions and device-group grants.
- Remove decommissioned devices and revoke associated enrollment/invitation material.
- Rotate credentials when compromise is suspected and review authentication/activity logs.

## GHCR mirror

Compose expects `ghcr.io/rogerbergling/meshcentral:1.3.2`. Run the manually triggered **Mirror MeshCentral image** GitHub Actions workflow with version `1.3.2` to copy the official multi-architecture image into that namespace. The workflow uses its `GITHUB_TOKEN` with `packages: write`; no registry password is stored in this repository.

The target package was not found during the latest anonymous registry check. The workflow has not run from this environment, so the target must be published before Compose can pull it. As a temporary explicit override only, set `MESHCENTRAL_IMAGE=ghcr.io/ylianst/meshcentral:1.3.2` to use the upstream image directly.

#!/usr/bin/env python3
"""Generate MeshCentral config.json from the repository's environment file."""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$",
    re.IGNORECASE,
)


def read_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise ValueError(f"Environment file not found: {path}. Copy .env.example to .env first.")
    values: dict[str, str] = {}
    for number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            raise ValueError(f"{path}:{number}: expected KEY=VALUE")
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not re.fullmatch(r"[A-Z_][A-Z0-9_]*", key):
            raise ValueError(f"{path}:{number}: invalid variable name")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


def boolean(values: dict[str, str], key: str) -> bool:
    value = values.get(key, "false").strip().lower()
    if value not in {"true", "false"}:
        raise ValueError(f"{key} must be true or false")
    return value == "true"


def allowed_origins(values: dict[str, str]) -> list[str]:
    hostname = values["MESHCENTRAL_HOSTNAME"]
    raw = values.get("MESHCENTRAL_ALLOWED_ORIGINS", f"{hostname},localhost,127.0.0.1")
    origins: list[str] = []
    for item in raw.split(","):
        origin = item.strip().lower()
        if not origin:
            continue
        valid = origin == "localhost" or HOSTNAME_RE.fullmatch(origin) is not None
        if not valid:
            try:
                valid = ipaddress.ip_address(origin).version == 4
            except ValueError:
                valid = False
        if not valid:
            raise ValueError(
                "MESHCENTRAL_ALLOWED_ORIGINS entries must be hostnames or IPv4 "
                f"addresses without schemes, ports, or paths: {item!r}"
            )
        if origin not in origins:
            origins.append(origin)
    if not origins:
        raise ValueError("MESHCENTRAL_ALLOWED_ORIGINS must contain at least one hostname")
    return origins


def port(values: dict[str, str], key: str) -> int:
    try:
        value = int(values[key])
    except (KeyError, ValueError) as exc:
        raise ValueError(f"{key} must be a TCP port from 1 to 65535") from exc
    if not 1 <= value <= 65535:
        raise ValueError(f"{key} must be a TCP port from 1 to 65535")
    return value


def validate(values: dict[str, str]) -> None:
    hostname = values.get("MESHCENTRAL_HOSTNAME", "")
    if not HOSTNAME_RE.fullmatch(hostname):
        raise ValueError("MESHCENTRAL_HOSTNAME must be a valid DNS hostname")
    email = values.get("LETSENCRYPT_EMAIL", "")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or email.endswith("example.com"):
        raise ValueError("LETSENCRYPT_EMAIL must be a real, non-example email address")
    password = values.get("MESHCENTRAL_BACKUP_PASSWORD", "")
    if len(password) < 32 or password.startswith("REPLACE_"):
        raise ValueError("MESHCENTRAL_BACKUP_PASSWORD must be replaced with at least 32 random characters")
    for key in ("AGENT_ADVERTISED_PORT", "ADMIN_ADVERTISED_PORT", "HTTP_ADVERTISED_PORT"):
        port(values, key)
    boolean(values, "LETSENCRYPT_PRODUCTION")
    boolean(values, "MESHCENTRAL_NEW_ACCOUNTS")


def build_config(values: dict[str, str]) -> dict:
    hostname = values["MESHCENTRAL_HOSTNAME"]
    return {
        "$schema": "https://raw.githubusercontent.com/Ylianst/MeshCentral/master/meshcentral-config-schema.json",
        "settings": {
            "cert": hostname,
            "WANonly": True,
            "exactPorts": True,
            "port": 8443,
            "aliasPort": port(values, "ADMIN_ADVERTISED_PORT"),
            "agentPort": 9443,
            "agentAliasPort": port(values, "AGENT_ADVERTISED_PORT"),
            "agentPortTls": True,
            "redirPort": 8080,
            "redirAliasPort": port(values, "HTTP_ADVERTISED_PORT"),
            "mpsPort": 0,
            "selfUpdate": False,
            "sessionSameSite": "strict",
            "authLog": "/opt/meshcentral/meshcentral-data/auth.log",
            "maxInvalidLogin": {"time": 10, "count": 5, "coolofftime": 30},
            "maxInvalid2fa": {"time": 10, "count": 5, "coolofftime": 30},
            "agentEnrollmentRateLimitByIP": {"agents": 10, "minutes": 10, "autoBlock": True},
            "autoBackup": {
                "backupIntervalHours": 24,
                "keepLastDaysBackup": 14,
                "zipPassword": values["MESHCENTRAL_BACKUP_PASSWORD"],
                "backupPath": "/opt/meshcentral/meshcentral-backups",
            },
            "plugins": {"enabled": False},
        },
        "domains": {
            "": {
                "title": "Mesh Central Remote Support",
                "title2": "Self-hosted MeshCentral",
                "allowedOrigin": allowed_origins(values),
                "newAccounts": boolean(values, "MESHCENTRAL_NEW_ACCOUNTS"),
                "passwordRequirements": {
                    "min": 14,
                    "max": 128,
                    "upper": 1,
                    "lower": 1,
                    "numeric": 1,
                    "nonalpha": 1,
                    "force2factor": True,
                    "banCommonPasswords": True,
                },
                "notificationMessages": {
                    "title": "Mesh Central Remote Support",
                    "desktop": "{0} started a remote support desktop session.",
                    "terminal": "{0} started a remote support terminal session.",
                    "files": "{0} started a remote support file session.",
                },
                "userConsentFlags": {
                    "desktopnotify": True,
                    "terminalnotify": True,
                    "filenotify": True,
                },
                "userSessionIdleTimeout": 30,
                "logoutOnIdleSessionTimeout": False,
            }
        },
        "letsencrypt": {
            "email": values["LETSENCRYPT_EMAIL"],
            "names": hostname,
            "production": boolean(values, "LETSENCRYPT_PRODUCTION"),
            "rsaKeySize": 3072,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--output", type=Path, default=ROOT / "deploy" / "meshcentral" / "config.json")
    args = parser.parse_args()
    try:
        values = read_env(args.env_file)
        validate(values)
        config = build_config(values)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        args.output.chmod(0o600)
    except (OSError, ValueError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

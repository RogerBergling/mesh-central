#!/usr/bin/env python3
"""Validate generated configuration and report exposure/bootstrap warnings."""

from __future__ import annotations

import argparse
import ipaddress
import json
import sys
from pathlib import Path

from configure import ROOT, read_env


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--config", type=Path, default=ROOT / "deploy" / "meshcentral" / "config.json")
    args = parser.parse_args()
    warnings: list[str] = []
    try:
        env = read_env(args.env_file)
        config = json.loads(args.config.read_text(encoding="utf-8"))
        settings = config["settings"]
        domain = config["domains"][""]
        assert settings["agentPort"] == 9443
        assert settings["port"] == 8443
        assert settings["agentAliasPort"] == int(env["AGENT_ADVERTISED_PORT"])
        assert settings["aliasPort"] == int(env["ADMIN_ADVERTISED_PORT"])
        assert settings["cert"] == env["MESHCENTRAL_HOSTNAME"]
        assert settings["cert"] in domain["allowedOrigin"]
        assert domain["allowedOrigin"]
        assert domain["passwordRequirements"]["force2factor"] is True
        assert settings["autoBackup"]["zipPassword"] == env["MESHCENTRAL_BACKUP_PASSWORD"]
        for key in ("AGENT_BIND", "ADMIN_BIND", "HTTP_BIND"):
            ipaddress.ip_address(env[key])
    except (AssertionError, KeyError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Deployment validation failed: {exc}", file=sys.stderr)
        return 1

    if env.get("LETSENCRYPT_PRODUCTION", "false").lower() != "true":
        warnings.append("Let's Encrypt staging is enabled; production agents/browsers may not trust the certificate.")
    if env.get("MESHCENTRAL_NEW_ACCOUNTS", "true").lower() == "true":
        warnings.append("New-account creation is enabled for bootstrap; disable it after creating the administrator.")
    if not ipaddress.ip_address(env["ADMIN_BIND"]).is_loopback:
        warnings.append("Admin binding is not loopback; confirm LAN/VPN firewall restrictions before starting.")

    print("Deployment configuration is internally consistent.")
    for warning in warnings:
        print(f"WARNING: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

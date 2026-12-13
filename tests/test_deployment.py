from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIGURE = ROOT / "scripts" / "configure.py"


VALID_ENV = """\
MESHCENTRAL_IMAGE=ghcr.io/rogerbergling/mesh-central:1.3.2
MESHCENTRAL_HOSTNAME=mesh-central.bergling.net
MESHCENTRAL_ALLOWED_ORIGINS=mesh-central.bergling.net,web.bergling.internal,localhost,127.0.0.1
LETSENCRYPT_EMAIL=support@bergling.net
LETSENCRYPT_PRODUCTION=false
MESHCENTRAL_NEW_ACCOUNTS=true
MESHCENTRAL_BACKUP_PASSWORD=0123456789abcdef0123456789abcdef
AGENT_BIND=127.0.0.1
AGENT_PUBLISHED_PORT=9443
AGENT_ADVERTISED_PORT=443
ADMIN_BIND=127.0.0.1
ADMIN_PUBLISHED_PORT=8443
ADMIN_ADVERTISED_PORT=8443
HTTP_BIND=127.0.0.1
HTTP_PUBLISHED_PORT=8080
HTTP_ADVERTISED_PORT=80
"""


class ConfigurationTests(unittest.TestCase):
    def generate(self, env_text: str = VALID_ENV) -> tuple[subprocess.CompletedProcess[str], dict | None]:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env_path = root / ".env"
            output_path = root / "config.json"
            env_path.write_text(env_text, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(CONFIGURE), "--env-file", str(env_path), "--output", str(output_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            config = json.loads(output_path.read_text(encoding="utf-8")) if output_path.exists() else None
            return result, config

    def test_generates_split_listeners_and_security_settings(self) -> None:
        result, config = self.generate()
        self.assertEqual(result.returncode, 0, result.stderr)
        assert config is not None
        settings = config["settings"]
        self.assertEqual(settings["agentPort"], 9443)
        self.assertEqual(settings["agentAliasPort"], 443)
        self.assertEqual(settings["port"], 8443)
        self.assertTrue(settings["agentPortTls"])
        self.assertTrue(settings["WANonly"])
        self.assertFalse(settings["selfUpdate"])
        self.assertEqual(settings["mpsPort"], 0)
        self.assertEqual(
            config["domains"][""]["allowedOrigin"],
            ["mesh-central.bergling.net", "web.bergling.internal", "localhost", "127.0.0.1"],
        )
        self.assertTrue(config["domains"][""]["passwordRequirements"]["force2factor"])
        self.assertFalse(config["letsencrypt"]["production"])
        self.assertNotIn("customFiles", config["domains"][""])

    def test_bootstrap_accounts_can_be_disabled(self) -> None:
        result, config = self.generate(VALID_ENV.replace("MESHCENTRAL_NEW_ACCOUNTS=true", "MESHCENTRAL_NEW_ACCOUNTS=false"))
        self.assertEqual(result.returncode, 0, result.stderr)
        assert config is not None
        self.assertFalse(config["domains"][""]["newAccounts"])

    def test_rejects_example_email(self) -> None:
        result, config = self.generate(VALID_ENV.replace("support@bergling.net", "admin@example.com"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(config)

    def test_rejects_short_backup_password(self) -> None:
        result, config = self.generate(VALID_ENV.replace("0123456789abcdef0123456789abcdef", "short"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(config)

    def test_rejects_url_as_allowed_origin(self) -> None:
        result, config = self.generate(
            VALID_ENV.replace(
                "MESHCENTRAL_ALLOWED_ORIGINS=mesh-central.bergling.net,web.bergling.internal,localhost,127.0.0.1",
                "MESHCENTRAL_ALLOWED_ORIGINS=https://web.bergling.internal:8031",
            )
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(config)

    def test_generated_secret_is_ignored(self) -> None:
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("deploy/meshcentral/config.json", ignore)

    def test_safe_default_bindings(self) -> None:
        example = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("AGENT_BIND=127.0.0.1", example)
        self.assertIn("ADMIN_BIND=127.0.0.1", example)
        self.assertIn("HTTP_BIND=127.0.0.1", example)
        self.assertIn("MESHCENTRAL_IMAGE=ghcr.io/rogerbergling/mesh-central:1.3.2", example)
        self.assertIn("web.bergling.internal", example)
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("${ADMIN_BIND:-127.0.0.1}", compose)
        self.assertIn("${MESHCENTRAL_IMAGE:-ghcr.io/rogerbergling/mesh-central:1.3.2}", compose)
        self.assertIn("DYNAMIC_CONFIG: \"false\"", compose)

    def test_mirror_workflow_is_manual_and_targets_repository_name(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "mirror-mesh-central.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("\n  push:", workflow)
        self.assertIn("packages: write", workflow)
        self.assertIn('ghcr.io/${owner}/${image}', workflow)
        self.assertIn('REPOSITORY: ${{ github.repository }}', workflow)

    def test_proxy_reference_has_agent_route_but_no_public_admin_route(self) -> None:
        fragment = (ROOT / "deploy" / "haproxy" / "meshcentral.cfg.example").read_text(encoding="utf-8")
        self.assertIn("req.ssl_sni -i mesh-central.bergling.net", fragment)
        self.assertIn("server meshcentral 127.0.0.1:9443 check", fragment)
        self.assertIn("127.0.0.1:8080", fragment)
        self.assertNotIn("server meshcentral 127.0.0.1:8443", fragment)
        self.assertIn("no public admin backend", fragment)

    def test_readme_describes_meshcentral_and_https_flow(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("How HTTPS on port 443 works", readme)
        self.assertIn("MeshCentral", readme)
        self.assertIn("mesh-central.bergling.net", readme)
        self.assertIn("MESHCENTRAL_ALLOWED_ORIGINS", readme)
        self.assertIn("Invalid origin in HTTP request", readme)

    def test_no_stale_c2_project_identifiers(self) -> None:
        stale = ("c2.bergling.net", "ghcr.io/rogerbergling/meshcentral", "meshcentral-support")
        for path in (ROOT / "README.md", ROOT / ".env.example", ROOT / "compose.yaml"):
            text = path.read_text(encoding="utf-8")
            for marker in stale:
                self.assertNotIn(marker, text, f"{marker} remains in {path.name}")


if __name__ == "__main__":
    unittest.main()

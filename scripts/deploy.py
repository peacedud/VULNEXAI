"""Start or update the complete HTTPS stack on a dedicated Docker host."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.request import urlopen
from urllib.error import URLError

from setup import initialize

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = [
    "docker",
    "compose",
    "--project-name",
    "vulnex-live",
    "-f",
    "docker-compose.yml",
    "-f",
    "compose.app.yml",
    "-f",
    "compose.production.yml",
]


def hostname(raw):
    raw = raw.strip().lower()
    pattern = r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
    if (
        len(raw) > 253
        or not re.fullmatch(pattern, raw)
        or raw.split(".")[-1]
        in {
            "internal",
            "local",
            "localhost",
            "invalid",
            "test",
            "example",
            "lan",
            "arpa",
        }
    ):
        raise argparse.ArgumentTypeError(
            "Provide a public DNS hostname without a protocol, port or path."
        )
    return raw


def check_config(services, domain):
    for name, service in services.items():
        if name != "gateway" and service.get("ports"):
            raise RuntimeError(f"Unexpected public port on {name}.")
    ports = {
        (int(p["target"]), int(p["published"])) for p in services["gateway"]["ports"]
    }
    if ports != {(80, 80), (443, 443)}:
        raise RuntimeError("Unexpected HTTPS gateway ports.")
    api = services["api"]["environment"]
    if api["APP_URL"] != "https://" + domain or api.get("ADDITIONAL_ORIGIN"):
        raise RuntimeError("Invalid origin configuration.")
    if not api.get("ENCRYPTION_KEY"):
        raise RuntimeError("Missing encryption key in .env.")
    if not services["worker"].get("read_only") or set(
        services["worker"]["networks"]
    ) != {"restricted"}:
        raise RuntimeError("Worker isolation is missing.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("domain", type=hostname)
    p.add_argument(
        "--check",
        action="store_true",
        help="Generate missing secrets and validate the configuration without starting services.",
    )
    a = p.parse_args()
    os.chdir(ROOT)
    os.environ["SITE_HOST"] = a.domain
    initialize(ROOT)
    # Render in memory. Compose output contains credentials and must not reach logs.
    resolved = json.loads(
        subprocess.check_output([*COMPOSE, "config", "--format", "json"])
    )
    check_config(resolved["services"], a.domain)
    if not resolved["networks"]["restricted"]["internal"]:
        raise RuntimeError("Worker network must be internal.")
    print("Validated HTTPS configuration for", a.domain, flush=True)
    if a.check:
        return
    subprocess.run([*COMPOSE, "build", "api", "web"], check=True)
    subprocess.run(
        [*COMPOSE, "up", "-d", "--no-build", "--wait", "--wait-timeout", "240"],
        check=True,
    )
    base = "https://" + a.domain
    for attempt in range(24):
        try:
            with urlopen(base + "/api/v1/health", timeout=5) as response:
                if response.geturl() == base + "/api/v1/health" and json.loads(
                    response.read(4096)
                ) == {"status": "ok"}:
                    print("VULNEX AI is responding at", base)
                    return
        except (URLError, TimeoutError, ValueError):
            pass
        time.sleep(5)
    raise SystemExit(
        "HTTPS health check failed. Verify public DNS, ports 80 and 443, and gateway logs."
    )


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, RuntimeError, FileNotFoundError) as error:
        sys.exit(str(error))

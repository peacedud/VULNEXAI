"""Snapshot API and UI contracts for other clients. Run after migrations."""

import json, os, re, sys
from pathlib import Path

base = Path(__file__).resolve().parents[1]
os.chdir(base)
sys.path.insert(0, str(base / "apps/api"))
from main import app


def write(path, data):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


spec = app.openapi()
write("packages/shared-types/openapi.json", spec)
for key in ("Scope", "Draft", "Decision", "Format"):
    write(
        "packages/validation/" + key + ".schema.json",
        spec["components"]["schemas"][key],
    )
styles = Path("apps/web/app/globals.css").read_text()
write(
    "packages/ui/tokens.json",
    {
        theme: dict(re.findall(r"--([a-z]+):\s*([^;]+);", body))
        for theme, body in zip(
            ("light", "dark"),
            re.findall(
                r'(?:^:root|^\[data-theme="dark"\])\s*\{([^}]+)\}', styles, re.M
            ),
        )
    },
)

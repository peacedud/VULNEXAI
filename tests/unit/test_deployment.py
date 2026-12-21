import sys
from pathlib import Path
import pytest
from argparse import ArgumentTypeError
from cryptography.fernet import Fernet
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from deploy import hostname, check_config
from setup import initialize


def test_generate_and_preserve(tmp_path):
    (tmp_path / ".env.example").write_bytes((ROOT / ".env.example").read_bytes())
    assert initialize(tmp_path)
    file = tmp_path / ".env"
    assert file.stat().st_mode & 0o777 == 0o600
    config = dotenv_values(file)
    assert config["POSTGRES_PASSWORD"] != config["APP_DB_PASSWORD"]
    Fernet(config["ENCRYPTION_KEY"].encode())
    contents = file.read_bytes()
    assert not initialize(tmp_path) and file.read_bytes() == contents


def test_host():
    assert hostname("App.Example.org") == "app.example.org"
    for raw in [
        "localhost",
        "127.0.0.1",
        "a.local",
        "-a.example.org",
        "https://app.example.org",
        "fake.example.org/path",
        "foo.example.org:8000",
    ]:
        with pytest.raises(ArgumentTypeError):
            hostname(raw)


def test_exposed_ports_fail_closed():
    with pytest.raises(RuntimeError, match="Unexpected public port"):
        check_config(
            {"postgres": {"ports": [{"target": 5432, "published": "5432"}]}},
            "review.example.org",
        )

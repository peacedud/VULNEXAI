"""Create a source-only archive. Fails closed if local credentials are present."""

from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from dotenv import dotenv_values

root = Path(__file__).resolve().parents[1]
output = root.parent / "VULNEX-AI.zip"
exclude = {
    ".venv",
    ".env",
    ".local",
    ".pytest_cache",
    ".ruff_cache",
    ".git",
    "node_modules",
    ".next",
    "__pycache__",
    "vs",
}
secrets = [
    value.encode()
    for key, value in dotenv_values(root / ".env").items()
    if value and (key.endswith(("PASSWORD", "KEY", "SECRET")) or key == "ADMIN_USER_ID")
]
with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:

    def files(directory):
        for path in sorted(directory.iterdir()):
            if (
                path.is_symlink()
                or path.name in exclude
                or path.suffix in {".pyc", ".log", ".tsbuildinfo", ".db"}
            ):
                continue
            if path.name.startswith(".env") and path.name != ".env.example":
                continue
            if path.is_dir():
                yield from files(path)
            elif path.is_file():
                yield path

    for path in files(root):
        data = path.read_bytes()
        if any(secret in data for secret in secrets):
            raise RuntimeError("Secret in " + str(path))
        archive.write(path, root.name + "/" + path.relative_to(root).as_posix())
with ZipFile(output) as archive:
    assert archive.testzip() is None
    assert archive.read("vulnex-ai/README.md").startswith(b"# VULNEX AI")
    print(output, len(archive.namelist()), "files", output.stat().st_size, "bytes")

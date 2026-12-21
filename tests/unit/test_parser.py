import io, zipfile, subprocess, sys, json
from pathlib import Path
import pytest
from parser import analyze


def archive(files):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
    return output.getvalue()


def test_import():
    content = Path("tests/fixtures/review.sarif").read_bytes()
    raw = archive(
        {"example.py": "print(1)", "one.sarif": content, "two.sarif": content}
    )
    p = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "services/analysis-worker/parser.py",
            "test.zip",
            "File",
        ],
        input=raw,
        capture_output=True,
    )
    assert p.returncode == 0, p.stderr
    result = json.loads(p.stdout)
    assert result["summary"]["duplicates"] == 1
    assert result["findings"][0]["state"] == "Evidence Supported"
    assert b"Synthetic review" not in p.stdout


@pytest.mark.parametrize(
    "path", ["../test.py", "/file.py", "test.zip", "path\\bad.py", "./file.py"]
)
def test_bad_archive(path):
    with pytest.raises(ValueError):
        analyze("a.zip", archive({path: "x"}), "File")


def test_manifest():
    result = analyze(
        "requirements.txt", Path("tests/fixtures/requirements.txt").read_bytes(), "File"
    )
    assert len(result["findings"]) == 1 and result["summary"]["dependencies"] == 2

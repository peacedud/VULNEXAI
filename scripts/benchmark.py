"""Reproducibility checks on fixed synthetic manifests, no network."""

import json, statistics, time, sys, subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
cases = [
    ("requests==2.32.0", False),
    ("example", True),
    ("package>=1.0", True),
    ("# a comment", False),
    ("package~=2.0", True),
    ("example==1.2.3", False),
]
times = []
tp = fp = fn = fail = 0
for text, expected in cases:
    start = time.perf_counter()
    r = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            str(root / "services/analysis-worker/parser.py"),
            "requirements.txt",
            "File",
        ],
        input=text.encode(),
        capture_output=True,
        timeout=14,
    )
    times.append((time.perf_counter() - start) * 1000)
    if r.returncode:
        fail += 1
        continue
    positive = bool(json.loads(r.stdout)["findings"])
    tp += positive and expected
    fp += positive and not expected
    fn += not positive and expected
print(
    json.dumps(
        {
            "task": "Flexible Python requirement declarations only",
            "cases": len(cases),
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "parser_failures": fail,
            "median_process_ms": round(statistics.median(times), 2),
            "ai_enabled": False,
        },
        indent=2,
    )
)

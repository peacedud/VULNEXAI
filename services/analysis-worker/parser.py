"""Offline inventory and SARIF normalization. Stdlib only. Invoked with -I -S."""

from collections import Counter
import ctypes as c
import encodings.cp437
import errno
import hashlib
import io
import json
from pathlib import PurePosixPath
import re
import resource
import stat
import sys
import zipfile

LANG = {
    ext: lang
    for lang, group in {
        "Python": "py pyw",
        "JavaScript": "js jsx mjs cjs",
        "TypeScript": "ts tsx",
        "Java": "java",
        "C": "c h",
        "C++": "cc cpp hpp cxx",
        "PHP": "php",
        "HTML": "html htm",
        "JSON": "json",
        "YAML": "yaml yml",
        "XML": "xml",
        "Configuration": "config conf ini toml properties cfg env",
        "Manifest": "txt lock gradle mod sum",
        "SARIF": "sarif",
        "Go": "go",
        "Rust": "rs",
        "CSS": "css",
        "Ruby": "rb",
        "SQL": "sql",
        "Documentation": "md rst",
        "Text": "csv",
    }.items()
    for ext in group.split()
}
LANG["dockerfile"] = "Dockerfile"
LIMIT = 500


def restrict():
    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    resource.setrlimit(resource.RLIMIT_AS, (335544320, 335544320))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    ctx = c.c_void_p(lib.seccomp_init(0x50000 | errno.EPERM))
    if not ctx:
        raise RuntimeError()
    for name in "read write close fstat lseek brk mmap munmap mremap mprotect madvise futex getpid gettid clock_gettime rt_sigaction rt_sigreturn rt_sigprocmask exit exit_group".split():
        nr = lib.seccomp_syscall_resolve_name(name.encode())
        if nr >= 0 and lib.seccomp_rule_add(ctx, 0x7FFF0000, nr, 0):
            raise RuntimeError()
    if lib.seccomp_load(ctx):
        raise RuntimeError()


def require(condition):
    if not condition:
        raise ValueError()


def documents(filename, raw):
    if not filename.lower().endswith(".zip"):
        require(len(raw) > 0)
        yield filename, raw
        return
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = set()
        total = 0
        require(0 < len(archive.infolist()) <= 1200)
        for item in archive.infolist():
            path = item.orig_filename.rstrip("/")
            parts = path.split("/")
            typ = stat.S_IFMT(item.external_attr >> 16)
            require(typ in (0, stat.S_IFREG, stat.S_IFDIR) and not item.flag_bits & 1)
            require(
                len(path) <= 240
                and not re.search(r"[:\\\x00-\x1f]", path)
                and all(p not in (".", "..", "") for p in parts)
            )
            require(len(parts) <= 16 and path.casefold() not in names)
            names.add(path.casefold())
            if item.is_dir():
                continue
            total += item.file_size
            require(
                item.compress_type in (0, 8)
                and total <= 24 * 1024**2
                and item.file_size <= 8 * 1024**2
                and item.file_size <= max(4096, item.compress_size * 100)
            )
            require(
                not path.lower().endswith(
                    (
                        ".zip",
                        ".tar",
                        ".tgz",
                        ".gz",
                        ".bz2",
                        ".7z",
                        ".rar",
                        ".xz",
                        ".jar",
                        ".war",
                        ".exe",
                        ".dll",
                        ".so",
                        ".bin",
                        ".class",
                        ".pyc",
                    )
                )
            )
            with archive.open(item) as entry:
                content = entry.read(item.file_size + 1)
            require(
                len(content) == item.file_size
                and not content.startswith((b"PK\x03\x04", b"MZ", b"\x7fELF"))
            )
            yield path, content


def identifier(value, limit=100):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[a-zA-Z0-9_ .@/+()-]{1,180}", value)
        or len(value) > limit
    ):
        return "Withheld"
    if re.search(
        r"(?i)(?:[A-Za-z0-9_-]{28,}|gh[pousr]_|AKIA[A-Z0-9]|sk-|token[=.]|secret[=.])",
        value,
    ):
        return "Withheld"
    return value.strip()


def normalize(doc, paths):
    require(
        isinstance(doc, dict)
        and doc.get("version") == "2.1.0"
        and isinstance(doc.get("runs"), list)
        and doc["runs"]
    )
    for run in doc["runs"]:
        driver = run["tool"]["driver"]
        tool = identifier(driver["name"], 60)
        rules = {x["id"]: x for x in driver.get("rules", [])}
        require(isinstance(run.get("results"), list))
        for item in run["results"]:
            require(isinstance(item, dict) and isinstance(item.get("message"), dict))
            if item.get("kind") in ("pass", "open", "notApplicable"):
                continue
            rid = item.get("ruleId") or "Unspecified"
            info = rules.get(rid, {})
            rule = identifier(rid)
            title = (
                identifier(info.get("name") or rid).replace("-", " ").replace("_", " ")
            )
            level = item.get(
                "level", info.get("defaultConfiguration", {}).get("level", "warning")
            )
            severity = {
                "error": "High",
                "warning": "Medium",
                "note": "Low",
                "none": "Informational",
            }.get(level)
            require(severity)
            why = f"Mapped from the SARIF level {level}. This is a triage priority."
            props = info.get("properties", {}) | item.get("properties", {})
            score = str(props.get("security-severity", ""))
            if re.fullmatch(r"(?:[0-9]|10)(?:\.[0-9])?", score) and float(score) <= 10:
                s = float(score)
                severity = (
                    "Critical"
                    if s >= 9
                    else "High"
                    if s >= 7
                    else "Medium"
                    if s >= 4
                    else "Low"
                    if s > 0
                    else "Informational"
                )
                why = f"Imported security-severity {score} out of 10. No independent CVSS calculation."
            tags = " ".join([rid, *props.get("tags", [])])[:2048]
            cwe = re.search(r"\bCWE[-/]?(\d{1,5})\b", tags, re.I)
            cve = re.search(r"\bCVE-\d{4}-\d{4,9}\b", tags, re.I)
            loc = (item.get("locations") or [{}])[0].get("physicalLocation", {})
            uri = loc.get("artifactLocation", {}).get("uri", "")
            line = loc.get("region", {}).get("startLine")
            require(line is None or type(line) is int and 0 < line < 100000000)
            path = (
                identifier(uri, 160)
                if uri and not uri.startswith("/") and ".." not in uri
                else "Withheld"
            )
            matched = bool(
                uri in paths and line and line <= paths[uri] and path != "Withheld"
            )
            precision = str(props.get("precision", "unknown")).capitalize()
            yield dict(
                rule=rule,
                title=title or "Imported observation",
                source=tool,
                severity=severity,
                justification=why,
                component=path,
                line=line,
                cwe="CWE-" + cwe[1] if cwe else "",
                cve=cve[0].upper() if cve else "",
                confidence=precision
                if precision in ("High", "Medium", "Low")
                else "Unknown",
                state="Evidence Supported"
                if matched
                else "Requires Manual Verification",
                impact="Impact requires review against the affected component and its deployment.",
                recommendation="Compare the referenced revision with the original report, consult the tool guidance and document the outcome of a regression check.",
                evidence={
                    "format": "SARIF 2.1.0",
                    "rule": rule,
                    "level": level,
                    "file": path,
                    "line": line,
                    "location_in_upload": matched,
                    "limitations": "Only the first location is indexed. Location matching does not establish a vulnerability. Free text and source snippets were withheld.",
                },
            )


def analyze(filename, raw, mode):
    languages = Counter()
    paths = {}
    reports = []
    dependencies = []
    findings = []
    errors = []
    skipped = files = 0

    def dependency(name, version, path, pinned):
        require(len(dependencies) < 5000)
        name = identifier(name)
        ver = (
            version
            if isinstance(version, str)
            and re.fullmatch(r"[~^<>=* 0-9.x|,-]{1,35}", version)
            else "Withheld"
        )
        dependencies.append(
            {"name": name, "version": ver, "file": identifier(path, 160)}
        )
        if not pinned and name != "Withheld" and ver != "Withheld":
            findings.append(
                dict(
                    rule="VX-INVENTORY-01",
                    title="Flexible dependency version",
                    component=name,
                    source="VULNEX Inventory",
                    severity="Informational",
                    justification="The declaration allows version changes. This is a reproducibility observation.",
                    line=None,
                    cwe="",
                    cve="",
                    confidence="High",
                    state="Evidence Supported",
                    impact="Installations may resolve different versions when a lockfile is absent or ignored.",
                    recommendation="Check the resolved version in your build lockfile. Use a reviewed lockfile for repeatable builds.",
                    evidence={
                        "file": identifier(path, 160),
                        "package": name,
                        "declared": ver,
                        "limitations": "No package was installed. Lockfile resolution was not evaluated.",
                    },
                )
            )

    for path, content in documents(filename, raw):
        name = PurePosixPath(path).name.lower()
        ext = name.rsplit(".", 1)[-1]
        if (
            ext not in LANG
            or not content
            or b"\0" in content
            or name == ".env"
            or ".git" in path.split("/")
        ):
            skipped += 1
            continue
        try:
            body = content.decode("utf-8-sig")
        except UnicodeError:
            skipped += 1
            continue
        files += 1
        paths[path] = len(body.splitlines())
        languages[LANG[ext]] += 1
        if ext in ("json", "sarif"):
            try:
                doc = json.loads(body)
                if (
                    ext == "sarif"
                    or name.endswith(".sarif.json")
                    or isinstance(doc, dict)
                    and "runs" in doc
                ):
                    reports.append(doc)
                elif name == "package.json":
                    for group in (
                        "dependencies",
                        "devDependencies",
                        "peerDependencies",
                        "optionalDependencies",
                    ):
                        for package, v in doc.get(group, {}).items():
                            dependency(
                                package,
                                v,
                                path,
                                bool(re.fullmatch(r"\d+\.\d+\.\d+(?:-[\w.]+)?", v)),
                            )
                elif isinstance(doc, dict) and doc.get("bomFormat") == "CycloneDX":
                    for comp in doc.get("components", []):
                        dependency(comp["name"], comp.get("version", ""), path, True)
            except (ValueError, TypeError, KeyError, AttributeError):
                if not filename.lower().endswith(".zip"):
                    raise ValueError()
                errors.append("JSON or manifest could not be read.")
        elif name == "requirements.txt":
            for row in body.splitlines():
                m = re.fullmatch(
                    r"([a-zA-Z0-9_.-]+)\s*([0-9.~!<>=,* ]*)", row.split("#")[0].strip()
                )
                if m:
                    dependency(
                        m[1],
                        m[2] or "*",
                        path,
                        bool(re.fullmatch(r"==\s*[0-9.]+", m[2])),
                    )
                elif row.split("#")[0].strip():
                    skipped += 1
    require(files and (mode != "Website" or reports))
    for doc in reports:
        try:
            for result in normalize(doc, paths):
                findings.append(result)
                require(len(findings) <= 1000)
        except (ValueError, TypeError, AttributeError, KeyError, IndexError):
            if len(paths) == 1:
                raise ValueError()
            errors.append("Incomplete SARIF input.")
    unique = {}
    for item in findings:
        identity = [item[k] for k in ("source", "rule", "component", "line")] + [
            item["evidence"]["file"]
        ]
        key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        unique[key] = {**item, "fingerprint": key}
    require(len(unique) <= LIMIT)
    summary = {
        "files": files,
        "skipped": skipped,
        "languages": dict(languages),
        "dependencies": len(dependencies),
        "packages": dependencies[:200],
        "reports": len(reports),
        "duplicates": len(findings) - len(unique),
        "errors": list(set(errors)),
    }
    return {"summary": summary, "findings": list(unique.values())}


if __name__ == "__main__":
    import encodings.utf_8_sig  # noqa: F401 - load the codec before disabling file access

    restrict()
    try:
        output = analyze(sys.argv[1], sys.stdin.buffer.read(16777217), sys.argv[2])
        print(json.dumps(output, allow_nan=False))
    except Exception:
        sys.exit(3)

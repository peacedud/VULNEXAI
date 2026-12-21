"""Publish a clean main branch to a new private repository using GitHub CLI."""

import json
from pathlib import Path
import subprocess
import sys


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def main():
    if Path.cwd().resolve() != Path(__file__).resolve().parents[1]:
        raise SystemExit("Run from the repository root.")
    if output("git", "branch", "--show-current") != "main" or output(
        "git", "status", "--porcelain"
    ):
        raise SystemExit("Review and commit changes on main before publishing.")
    if "origin" in output("git", "remote").splitlines():
        raise SystemExit(
            "An origin already exists. Verify its owner, visibility and history before pushing."
        )
    if output("git", "ls-files", ".env", "*.key", "*.pem", "*.p12", "*.dump"):
        raise SystemExit("Remove private files from the Git history before publishing.")
    account = output("gh", "api", "user", "--jq", ".login")
    name = f"{account}/vulnex-ai"
    subprocess.run(
        [
            "gh",
            "repo",
            "create",
            name,
            "--private",
            "--source=.",
            "--remote=origin",
            "--description",
            "Private software inventory, security evidence review and reporting",
        ],
        check=True,
    )
    metadata = json.loads(
        output("gh", "repo", "view", name, "--json", "url,visibility")
    )
    if metadata["visibility"] != "PRIVATE":
        raise SystemExit("Visibility mismatch. No code was uploaded.")
    subprocess.run(
        [
            "git",
            "-c",
            "credential.https://github.com.helper=",
            "-c",
            "credential.https://github.com.helper=!gh auth git-credential",
            "push",
            "-u",
            "origin",
            "main",
        ],
        check=True,
    )
    head = output("gh", "api", f"repos/{name}/commits/main", "--jq", ".sha")
    if head != output("git", "rev-parse", "HEAD"):
        raise SystemExit("Remote commit did not match the local revision.")
    print(metadata["url"], head)


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))

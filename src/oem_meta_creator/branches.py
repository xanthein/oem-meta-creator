"""Existing meta package branches on Launchpad."""
import subprocess

REPO_URL = (
    "https://git.launchpad.net/~oem-solutions-engineers/pc-enablement/"
    "+git/oem-{project}-projects-meta"
)


def existing_branches(project: str, runner=subprocess.run) -> set:
    result = runner(
        ["git", "ls-remote", "--heads", REPO_URL.format(project=project)],
        capture_output=True,
        text=True,
        check=True,
    )
    branches = set()
    for line in result.stdout.splitlines():
        _, _, ref = line.partition("\t")
        if ref.startswith("refs/heads/"):
            branches.add(ref[len("refs/heads/"):])
    return branches


def meta_branch(platform: str, series: str) -> str:
    return f"{platform}-{series}-oem"

"""Fetch the OEM project book and helpers for its rows."""
import json
import re
import subprocess

from oem_meta_creator.config import ProjectConfig
from oem_meta_creator.tables import SkipError

SELECTED_STATUSES = ("In-Flight", "Planning")


def fetch_book(project: str, runner=subprocess.run) -> list:
    result = runner(
        [
            "gh",
            "api",
            f"repos/canonical/oem-project-book/contents/index.json?ref={project}",
            "-H",
            "Accept: application/vnd.github.raw",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def select_rows(rows: list, pc: ProjectConfig) -> list:
    return [row for row in rows if row.get(pc.status_field) in SELECTED_STATUSES]


def split_ids(raw: str, hex_ids: bool) -> list:
    ids = [part for part in re.split(r"[,\s]+", raw or "") if part]
    if hex_ids:
        ids = [re.sub(r"^0x", "", i, flags=re.IGNORECASE).lower() for i in ids]
    if not ids:
        raise SkipError("missing id")
    return ids


def strip_prefix(tag: str, prefixes: list) -> str:
    for prefix in prefixes:
        if tag.startswith(f"{prefix}-"):
            return tag[len(prefix) + 1:]
    return tag

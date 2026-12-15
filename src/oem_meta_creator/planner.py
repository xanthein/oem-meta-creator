"""Turn project book rows into pkg-<project>-meta commands or skip reasons."""
from dataclasses import dataclass

from oem_meta_creator.book import split_ids, strip_prefix
from oem_meta_creator.branches import meta_branch
from oem_meta_creator.config import ProjectConfig
from oem_meta_creator.jira_lookup import find_card
from oem_meta_creator.tables import SkipError, resolve_kernel, resolve_series


@dataclass(frozen=True)
class Plan:
    project: str
    platform: str
    series: str
    kernel: str
    jira: str
    ids: tuple
    wallpaper: str | None

    def command(self) -> list:
        cmd = [
            f"pkg-{self.project}-meta",
            "--jira", self.jira,
            "-s", self.series,
            "-k", self.kernel,
            "-p", self.platform,
            *self.ids,
        ]
        if self.wallpaper:
            cmd += ["-w", self.wallpaper]
        return cmd

    def meta_dir(self) -> str:
        return f"oem-{self.project}-{self.platform}-meta"


@dataclass(frozen=True)
class Skipped:
    project: str
    label: str
    reason: str


def _value(row: dict, field_name: str) -> str:
    raw = row.get(field_name)
    value = "" if raw is None else str(raw).strip()
    if not value:
        raise SkipError(f"missing {field_name}")
    return value


def _is_excluded(row: dict, pc: ProjectConfig) -> bool:
    status = str(row.get(pc.status_field) or "").strip().lower()
    return status.startswith(("cancel", "reject"))


def _id_index(all_rows: list, pc: ProjectConfig, prefixes: list) -> dict:
    """Map (Ubuntu version, board ID) to the platforms using it, ignoring cancelled/rejected rows."""
    index = {}
    for row in all_rows:
        if _is_excluded(row, pc):
            continue
        try:
            platform = strip_prefix(_value(row, pc.tag_field), prefixes)
            version = _value(row, pc.version_field)
            ids = split_ids(_value(row, pc.id_field), pc.hex_ids)
        except SkipError:
            continue
        for board_id in ids:
            index.setdefault((version, board_id), set()).add(platform)
    return index


def _check_shared_ids(platform, series, version, ids, pc, index, branches) -> None:
    for board_id in sorted(ids):
        for other in sorted(index.get((version, board_id), set()) - {platform}):
            if other in pc.skip:
                continue
            if meta_branch(other, series) in branches:
                raise SkipError(f"board ID {board_id} already used by {other}")
            raise SkipError(
                f"shares board ID {board_id} with {other}; add one to the skip list"
            )


def _plan_row(project, row, pc, prefixes, card_map, branches, index) -> Plan:
    tag = _value(row, pc.tag_field)
    raw_ids = _value(row, pc.id_field)
    raw_kernel = _value(row, pc.kernel_field)
    version = _value(row, pc.version_field)
    platform = strip_prefix(tag, prefixes)
    series = resolve_series(version)
    branch = meta_branch(platform, series)
    if branch in branches:
        raise SkipError(f"meta branch {branch} already exists")
    if platform in pc.skip:
        raise SkipError("skipped by config")
    ids = tuple(split_ids(raw_ids, pc.hex_ids))
    _check_shared_ids(platform, series, version, ids, pc, index, branches)
    kernel = resolve_kernel(version, raw_kernel)
    jira = find_card(card_map, tag, platform)
    wallpaper = None
    if pc.wallpaper:
        wallpaper = pc.wallpapers.get(platform, pc.wallpaper_default)
        if not wallpaper:
            raise SkipError(f"no wallpaper configured for {platform}")
    return Plan(project, platform, series, kernel, jira, ids, wallpaper)


def build_plans(project: str, rows: list, pc: ProjectConfig, prefixes: list,
                card_map: dict, branches: set, all_rows=None) -> tuple:
    all_rows = rows if all_rows is None else all_rows
    index = _id_index(all_rows, pc, prefixes)
    skipped = []
    groups = {}
    skipped_platforms = set()
    for row in rows:
        label = row.get(pc.tag_field) or row.get("Platform") or "?"
        try:
            p = _plan_row(project, row, pc, prefixes, card_map, branches, index)
        except SkipError as e:
            skipped.append(Skipped(project, label, str(e)))
            if row.get(pc.tag_field):
                skipped_platforms.add(strip_prefix(str(row[pc.tag_field]).strip(), prefixes))
            continue
        groups.setdefault((p.platform, p.series), []).append(p)

    plans = []
    for (platform, series), group in groups.items():
        first = group[0]
        if any((p.kernel, p.jira, p.wallpaper) != (first.kernel, first.jira, first.wallpaper)
               for p in group):
            skipped.append(Skipped(project, platform, "conflicting rows"))
            continue
        if platform in skipped_platforms:
            skipped.append(Skipped(project, platform, f"other rows for {platform} were skipped"))
            continue
        ids = tuple(dict.fromkeys(i for p in group for i in p.ids))
        plans.append(Plan(project, platform, series, first.kernel, first.jira, ids, first.wallpaper))

    known = {strip_prefix(str(row[pc.tag_field]).strip(), prefixes)
             for row in all_rows if row.get(pc.tag_field)}
    for entry in pc.skip:
        if entry not in known:
            skipped.append(Skipped(project, entry, "skip list entry matches no platform"))
    return plans, skipped

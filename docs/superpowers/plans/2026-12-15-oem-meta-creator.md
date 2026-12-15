# oem-meta-creator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A CLI that reads the OEM project book for stella/somerville/sutton, picks In-Flight/Planning platforms, and prints (or runs) the `pkg-<project>-meta` command for each one that has no meta branch yet.

**Architecture:** Small pure functions per source (book, branches, Jira, tables, config) feed a planner that turns rows into `Plan` or `Skipped` records; the CLI prints them and optionally runs them. All external calls (gh, git, Jira, pkg-*-meta) are injected so tests mock them.

**Tech Stack:** Python ≥3.10, setuptools, `atlassian-python-api`, `PyYAML`, pytest. External binaries: `gh`, `git`, `pkg-{stella,somerville,sutton}-meta`.

**Spec:** `docs/superpowers/specs/2026-12-15-oem-meta-creator-design.md`

## Global Constraints

- Projects: exactly `stella`, `somerville`, `sutton`. Jira project key = upper-case name.
- Selected statuses: exactly `In-Flight` or `Planning` (string equality, no case folding).
- Never guess: any argument that can't be derived → `Skipped` with a reason.
- Dry-run is the default; only `--run` executes.
- Jira URL `https://warthogs.atlassian.net/`; secrets `~/.config/secrets/jira_secrets.ini`, section `[jira account]`, keys `jira_email`, `jira_apitoken`.
- Meta repo: `https://git.launchpad.net/~oem-solutions-engineers/pc-enablement/+git/oem-<project>-projects-meta`; branch `<platform>-<series>-oem`.
- Local meta dir created by pkg tool: `oem-<project>-<platform>-meta`.
- Config default path `~/.config/oem-meta-creator/config.yaml`; file is optional.
- No code copied by import from checkbox-jira-bugger; copy the logic.

## Review Focus

1. Row missing the tag/id/kernel field entirely (keys vary per row) → skip with "missing <field>", not KeyError. (Task 4 test `test_missing_fields_skip`.)
2. Same `(platform, series)` from two rows with different kernels → one "conflicting rows" skip, no plan. (Task 4 `test_duplicate_conflict`.)
3. Jira component matched by two cards → skip "ambiguous Jira card", not first-wins. (Task 3 `test_ambiguous_component`.)
4. `gh`/`git ls-remote` failure → the whole project is reported as an error and other projects continue. (Task 5 `test_project_fetch_failure_continues`.)
5. Local dir `oem-<project>-<platform>-meta` already exists under `--workdir` → skipped before running. (Task 5 `test_run_skips_existing_dir`.)

---

### Task 1: Scaffolding, tables

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `src/oem_meta_creator/__init__.py`, `src/oem_meta_creator/tables.py`, `tests/__init__.py`, `tests/test_tables.py`

**Interfaces:**
- Produces:
  - `class SkipError(Exception)` in `tables.py` (message = reason; used by all later modules).
  - `SERIES: dict[str, str] = {"24.04": "noble", "26.04": "resolute"}`
  - `KERNELS: dict[tuple[str, str], str]` = `("26.04","7.0-oem")→"linux-oem-26.04a"`, `("26.04","7.3-oem")→"linux-oem-26.04b"`, `("26.04","7.0-hwe")→"linux-generic-hwe-26.04"`, `("24.04","7.0-hwe")→"linux-generic-hwe-24.04"`
  - `normalise_kernel(raw: str) -> str` (strip, lowercase, runs of whitespace → `-`)
  - `resolve_series(version: str) -> str` raises `SkipError("unknown Ubuntu version <v>")`
  - `resolve_kernel(version: str, raw: str) -> str` raises `SkipError("24.04 OEM kernels are out of scope")` for 24.04 + `*-oem`, else `SkipError("kernel not in table: <version> <normalised>")`

- [ ] **Step 1:** `git init` in `~/project/oem-meta-creator`; write `pyproject.toml` (name `oem-meta-creator`, deps `atlassian-python-api`, `PyYAML`; script `oem-meta-creator = "oem_meta_creator.cli:main"`; packages under `src`), `.gitignore` (`__pycache__/`, `*.egg-info/`, `.venv/`). Create venv: `python3 -m venv .venv && .venv/bin/pip install -e . pytest`.
- [ ] **Step 2: failing tests** in `tests/test_tables.py`:
```python
@pytest.mark.parametrize("raw,exp", [("7.3 OEM","7.3-oem"),("7.3-oem","7.3-oem"),(" 7.0-HWE ","7.0-hwe")])
def test_normalise_kernel(raw, exp): assert normalise_kernel(raw) == exp
def test_resolve_kernel_table():
    assert resolve_kernel("26.04","7.0-OEM") == "linux-oem-26.04a"
    assert resolve_kernel("26.04","7.3 OEM") == "linux-oem-26.04b"
    assert resolve_kernel("26.04","7.0-HWE") == "linux-generic-hwe-26.04"
    assert resolve_kernel("24.04","7.0-HWE") == "linux-generic-hwe-24.04"
def test_resolve_kernel_2404_oem_out_of_scope():
    with pytest.raises(SkipError, match="24.04 OEM kernels are out of scope"): resolve_kernel("24.04","6.17-OEM")
def test_resolve_kernel_unknown():
    with pytest.raises(SkipError, match="kernel not in table"): resolve_kernel("24.04","6.14-HWE")
def test_resolve_series():
    assert resolve_series("26.04") == "resolute"
    with pytest.raises(SkipError): resolve_series("22.04")
```
- [ ] **Step 3:** `.venv/bin/pytest tests/test_tables.py -v` → FAIL (import error).
- [ ] **Step 4:** Implement `tables.py`.
- [ ] **Step 5:** pytest → PASS.
- [ ] **Step 6:** `git add -A && git commit -m "feat: scaffolding and kernel/series tables"` (include `docs/`).

### Task 2: Config, book fetch, row helpers

**Files:**
- Create: `src/oem_meta_creator/config.py`, `src/oem_meta_creator/book.py`, `tests/test_config.py`, `tests/test_book.py`

**Interfaces:**
- Consumes: `SkipError`.
- Produces (`config.py`):
  - `@dataclass ProjectConfig: status_field: str; tag_field: str; id_field: str; kernel_field: str; version_field: str = "Ubuntu_Version"; hex_ids: bool = True; wallpaper: bool = False; wallpapers: dict[str, str] = {}; wallpaper_default: str | None = None`
  - `@dataclass Config: projects: dict[str, ProjectConfig]; strip_prefixes: list[str]`
  - `DEFAULT_PROJECTS` per spec mapping table: stella (`Status`, `Platform_Code_Name`, `System_Board_ID`, `Kernel_version`, wallpaper=True), sutton (`Status`, `Canonical_Platform_Code_name`, `BIOS_first_3_bytes`, `Kernel`, hex_ids=False), somerville (`Stage`, `Platform_Tag`, `BIOS_ID`, `Kernel_Version`). `strip_prefixes` default `["raccoon"]`.
  - `load_config(path: str) -> Config`: defaults; if the file exists, YAML shape `{strip_prefixes: [...], projects: {stella: {<field overrides>, wallpapers: {sharmee: stella-hp-wallpaper-helixpeak}, wallpaper_default: ...}}}` overrides per key. Comment in code: `# TODO: read wallpaper from index.json once the book carries it.`
  - `@dataclass JiraSecrets: jira_email: str; jira_apitoken: str`; `load_jira_secrets(path: str) -> JiraSecrets` (FileNotFoundError if unreadable).
- Produces (`book.py`):
  - `fetch_book(project: str, runner=subprocess.run) -> list[dict]`: runs `["gh","api",f"repos/canonical/oem-project-book/contents/index.json?ref={project}","-H","Accept: application/vnd.github.raw"]` with `capture_output=True, text=True, check=True`; `json.loads(stdout)`.
  - `select_rows(rows: list[dict], pc: ProjectConfig) -> list[dict]`
  - `split_ids(raw: str, hex_ids: bool) -> list[str]`: split on commas/whitespace, drop empties; if hex_ids strip leading `0x` case-insensitively and lowercase; raises `SkipError("missing id")` if result empty.
  - `strip_prefix(tag: str, prefixes: list[str]) -> str`: removes `<p>-` for the first matching p.

- [ ] **Step 1: failing tests**
```python
# test_config.py
def test_defaults_when_file_missing(tmp_path):
    c = load_config(str(tmp_path/"nope.yaml"))
    assert c.projects["somerville"].status_field == "Stage"
    assert c.projects["sutton"].hex_ids is False and c.strip_prefixes == ["raccoon"]
def test_yaml_overrides_wallpaper(tmp_path):
    p = tmp_path/"c.yaml"; p.write_text("projects:\n  stella:\n    wallpapers:\n      sharmee: stella-hp-wallpaper-helixpeak\n")
    c = load_config(str(p))
    assert c.projects["stella"].wallpapers == {"sharmee": "stella-hp-wallpaper-helixpeak"}
    assert c.projects["stella"].tag_field == "Platform_Code_Name"
def test_load_jira_secrets(tmp_path):  # ini with [jira account] jira_email/jira_apitoken
    ...assert fields read; missing file -> FileNotFoundError
# test_book.py
def test_select_rows_exact_status(): rows with Status In-Flight, Planning, "Rejected. Planning", Reviewing -> 2 kept
def test_split_ids():
    assert split_ids("8F0C, 8F0D", True) == ["8f0c","8f0d"]
    assert split_ids("0x0EE7\n0x0EE8", True) == ["0ee7","0ee8"]
    assert split_ids("0X0E06", True) == ["0e06"]
    assert split_ids("R3Q", False) == ["R3Q"]
    with pytest.raises(SkipError): split_ids("  ", True)
def test_strip_prefix():
    assert strip_prefix("raccoon-sharmee", ["raccoon"]) == "sharmee"
    assert strip_prefix("raccoon-temujin-refresh", ["raccoon"]) == "temujin-refresh"
    assert strip_prefix("sharmee", ["raccoon"]) == "sharmee"
def test_fetch_book_uses_gh(): fake runner records argv, returns stdout '[{"a":1}]' -> [{"a":1}]; argv[0:2]==["gh","api"] and "ref=stella" in argv[2]
```
- [ ] **Step 2:** pytest → FAIL. **Step 3:** implement. **Step 4:** pytest → PASS.
- [ ] **Step 5:** `git commit -am "feat: config and project book helpers"` (add new files).

### Task 3: Branch check and Jira lookup

**Files:**
- Create: `src/oem_meta_creator/branches.py`, `src/oem_meta_creator/jira_lookup.py`, `tests/test_branches.py`, `tests/test_jira_lookup.py`

**Interfaces:**
- Produces (`branches.py`):
  - `REPO_URL = "https://git.launchpad.net/~oem-solutions-engineers/pc-enablement/+git/oem-{project}-projects-meta"`
  - `existing_branches(project: str, runner=subprocess.run) -> set[str]`: `git ls-remote --heads <url>`, return names after `refs/heads/`.
  - `meta_branch(platform: str, series: str) -> str` → `f"{platform}-{series}-oem"`
- Produces (`jira_lookup.py`), logic copied from checkbox-jira-bugger `jira_project_config_generator.py`:
  - `JIRA_URL`, `JQL_ENABLE_PLATFORM_THEMES` (same text), `is_enable_platform_summary(summary) -> bool`, `fetch_enable_platform_themes(jira, project) -> list[dict]` (same paging via `enhanced_jql`).
  - `build_card_map(issues: list[dict]) -> dict[str, str | None]`: component → key for "Enable … Platform" cards with exactly one component; a component claimed by 2+ cards maps to `None` (no exception).
  - `find_card(card_map, tag: str, platform: str) -> str`: try `tag` then `platform`; `None` → `SkipError("ambiguous Jira card for <name>")`; absent → `SkipError("no Jira card for <tag>")`.
  - `make_jira(secrets: JiraSecrets)` → `Jira(url=JIRA_URL, username=..., password=..., cloud=True, api_version=2)`.

- [ ] **Step 1: failing tests**
```python
def test_existing_branches(): runner stdout "abc\trefs/heads/sharmee-resolute-oem\ndef\trefs/heads/x-noble-ubuntu\n" -> {"sharmee-resolute-oem","x-noble-ubuntu"}; argv contains "oem-stella-projects-meta"
def test_meta_branch(): assert meta_branch("sharmee","resolute") == "sharmee-resolute-oem"
def issue(key, summary, comps): return {"key":key,"fields":{"summary":summary,"components":[{"name":c} for c in comps]}}
def test_build_card_map_filters():
    m = build_card_map([issue("STELLA-4243","Enable Sharmee Platform",["raccoon-sharmee"]),
                        issue("STELLA-1","Enable thing",["x"]), issue("STELLA-2","Enable A Platform",["a","b"])])
    assert m == {"raccoon-sharmee":"STELLA-4243"}
def test_ambiguous_component():
    m = build_card_map([issue("S-1","Enable A Platform",["a"]), issue("S-2","Enable A2 Platform",["a"])])
    with pytest.raises(SkipError, match="ambiguous"): find_card(m,"a","a")
def test_find_card_falls_back_to_stripped():
    assert find_card({"sharmee":"STELLA-4243"},"raccoon-sharmee","sharmee") == "STELLA-4243"
    with pytest.raises(SkipError, match="no Jira card"): find_card({}, "raccoon-x","x")
def test_fetch_pages(): fake jira.enhanced_jql returns 2 pages (isLast False with token, then True) -> all issues; jql contains 'project = "STELLA"'
```
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS. **Step 5:** commit `"feat: meta branch check and Jira card lookup"`.

### Task 4: Planner

**Files:**
- Create: `src/oem_meta_creator/planner.py`, `tests/test_planner.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `@dataclass(frozen=True) Plan: project: str; platform: str; series: str; kernel: str; jira: str; ids: tuple[str, ...]; wallpaper: str | None`; methods `command() -> list[str]` = `[f"pkg-{project}-meta","--jira",jira,"-s",series,"-k",kernel,"-p",platform,*ids]` + `["-w", wallpaper]` if wallpaper; `meta_dir() -> str` = `f"oem-{project}-{platform}-meta"`.
  - `@dataclass(frozen=True) Skipped: project: str; label: str; reason: str` (label = tag if present, else `Platform` field, else `"?"`).
  - `build_plans(project: str, rows: list[dict], pc: ProjectConfig, prefixes: list[str], card_map: dict, branches: set[str]) -> tuple[list[Plan], list[Skipped]]`
- Per row (already status-filtered by caller): missing/empty tag/id/kernel/version → `Skipped("missing <field name>")`; series, kernel, ids, card via helpers (catch `SkipError`); wallpaper if `pc.wallpaper`: `pc.wallpapers.get(platform, pc.wallpaper_default)`, None → `Skipped("no wallpaper configured for <platform>")`. Then group by `(platform, series)`: kernel or jira differ → one `Skipped("conflicting rows")`; else union ids (keep first-seen order, dedupe). Finally `meta_branch in branches` → `Skipped("meta branch <b> already exists")`.

- [ ] **Step 1: failing tests** (use stella `ProjectConfig` from `DEFAULT_PROJECTS`, wallpapers `{"sharmee":"stella-hp-wallpaper-helixpeak"}`):
```python
ROW = {"Status":"In-Flight","Platform_Code_Name":"raccoon-sharmee","System_Board_ID":"8D3D","Kernel_version":"7.0-OEM","Ubuntu_Version":"26.04"}
CARDS = {"raccoon-sharmee":"STELLA-4243"}
def test_sharmee_command():
    plans, skipped = build_plans("stella",[ROW],pc,["raccoon"],CARDS,set())
    assert skipped == [] and plans[0].command() == ["pkg-stella-meta","--jira","STELLA-4243","-s","resolute","-k","linux-oem-26.04a","-p","sharmee","8d3d","-w","stella-hp-wallpaper-helixpeak"]
    assert plans[0].meta_dir() == "oem-stella-sharmee-meta"
def test_existing_branch_skipped(): branches={"sharmee-resolute-oem"} -> no plans, reason contains "already exists"
def test_missing_fields_skip(): row without "System_Board_ID" -> reason "missing System_Board_ID"
def test_no_wallpaper_skip(): wallpapers {} and no default -> reason startswith "no wallpaper"
def test_duplicate_rows_union(): two rows same tag, ids "8ED9" and "8ED9, 8EDA" -> one plan ids ("8ed9","8eda")
def test_duplicate_conflict(): same tag, kernels 7.0-OEM vs 7.3-OEM -> no plan, one Skipped "conflicting rows"
def test_sutton_no_wallpaper_no_hex(): sutton pc, row Canonical_Platform_Code_name raccoon-ediwell, BIOS_first_3_bytes R3Q, Kernel "7.3 OEM" -> command ends with ["-p","ediwell","R3Q"], no "-w"
```
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS. **Step 5:** commit `"feat: planner turning book rows into meta commands"`.

### Task 5: CLI and runner

**Files:**
- Create: `src/oem_meta_creator/cli.py`, `tests/test_cli.py`, `README.md` (install, config example with the wallpaper TODO, usage)

**Interfaces:**
- Consumes: all above.
- Produces:
  - `parse_args(argv) -> Namespace`: `--project` (append, choices, default all three), `--platform NAME` (filter on stripped platform), `--config` (default `~/.config/oem-meta-creator/config.yaml`), `--jira-secrets` (default `~/.config/secrets/jira_secrets.ini`), `--workdir` (default `.`), `--run`.
  - `collect(args, cfg, jira, runner=subprocess.run) -> tuple[list[Plan], list[Skipped]]`: per project fetch book/branches/cards; on any exception for a project, append `Skipped(project, "*", f"project error: {e}")` and continue.
  - `run_plans(plans, workdir: str, runner=subprocess.run) -> tuple[list[Plan], list[Skipped]]` (succeeded, failed-or-skipped): if `os.path.exists(join(workdir, plan.meta_dir()))` → `Skipped("local dir exists")`; else `runner(plan.command(), cwd=workdir)`; non-zero → `Skipped("exit <code>")`; continue.
  - `main(argv=None) -> None`: prints planned commands (`shlex.join`) and skipped `project label: reason`; with `--run` executes and prints a summary; `sys.exit(1)` if any run failed or a project error occurred, else 0.

- [ ] **Step 1: failing tests**
```python
def test_project_fetch_failure_continues(): fake runner raises CalledProcessError for "ref=sutton" gh call, works for stella -> stella plans present and Skipped(project="sutton", label="*") with "project error"
def test_run_skips_existing_dir(tmp_path): (tmp_path/"oem-stella-sharmee-meta").mkdir(); run_plans([plan], str(tmp_path), runner=boom) -> failed reason "local dir exists", runner not called
def test_run_continues_after_failure(tmp_path): runner returns returncode 1 then 0 for two plans -> 1 ok, 1 failed "exit 1"
def test_dry_run_default_does_not_execute(capsys, monkeypatch): patch collect to return one plan; main([]) prints "pkg-stella-meta --jira STELLA-4243" and runner never invoked
def test_platform_filter(): --platform sharmee keeps only that plan
```
- [ ] **Step 2:** FAIL. **Step 3:** implement (Jira client built in `main` from secrets; tests patch `collect`/`make_jira`). **Step 4:** full `.venv/bin/pytest -v` → all PASS.
- [ ] **Step 5: live smoke (dry-run only):** `.venv/bin/oem-meta-creator --project stella` → expect a plan line for sharmee **only if** its branch doesn't exist; since `sharmee-resolute-oem` exists, expect `meta branch sharmee-resolute-oem already exists` in the skipped list. Do **not** pass `--run`.
- [ ] **Step 6:** commit `"feat: CLI with dry-run default and runner"`.

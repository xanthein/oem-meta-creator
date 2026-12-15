# Skip platforms Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Skip platforms listed in a per-project config skip list, and automatically skip platforms that share a board ID with another platform on the same Ubuntu release.

**Architecture:** `build_plans` in `planner.py` gets the full book rows (`all_rows`) and reads `pc.skip`. A per-row check runs right after the branch check: skip list first, then the shared-ID lookup against an index built from `all_rows`. `cli.collect` passes the unfiltered rows.

**Tech Stack:** Python ≥3.10, pytest (existing repo `~/project/oem-meta-creator`).

**Spec:** `docs/superpowers/specs/2026-12-15-skip-platforms-design.md`

## Global Constraints

- Skip list: `ProjectConfig.skip: list` (default `[]`), short platform names (after `strip_prefix`).
- Reasons, exact text:
  - `skipped by config`
  - `board ID <id> already used by <other>`
  - `shares board ID <id> with <other>; add one to the skip list`
  - `skip list entry matches no platform` (label = the entry)
- Excluded statuses for the shared-ID index: the status value, lowercased and stripped, starts with `cancel` or `reject`.
- IDs are compared via `split_ids(raw, pc.hex_ids)`; same `Ubuntu_Version` only (compare `str(v).strip()`).
- Any one shared ID counts.

## Review Focus

1. Other row with an unparseable/missing ID, tag or version → ignored by the index, never crashes. (Task 1 `test_index_ignores_bad_rows`.)
2. A platform's duplicate rows (same tag twice) must not match themselves as "shared". (Task 1 `test_same_platform_duplicate_rows_not_shared`.)
3. A skip-list entry spelled with the prefix (`raccoon-temujin-refresh`) → treated as unmatched, with a warning (short names only). (Task 1 `test_unmatched_skip_entry_warns`.)
4. Original with an existing branch and a 24.04 row with the same ID → no effect across releases. (Task 1 `test_different_release_not_shared`.)
5. Skip entry name matches only a non-selected row (e.g. Delivered) → still counts as matching, no warning. (Task 1 `test_skip_entry_matching_delivered_row_no_warning`.)

---

### Task 1: Skip list and shared board ID in the planner

**Files:**
- Modify: `src/oem_meta_creator/config.py` (`ProjectConfig`), `src/oem_meta_creator/planner.py`, `src/oem_meta_creator/cli.py` (`collect`), `README.md`
- Test: `tests/test_planner.py`, `tests/test_cli.py`, `tests/test_config.py`

**Interfaces:**
- Consumes: `split_ids`, `strip_prefix`, `meta_branch`, `SkipError`, `Skipped`, `Plan`.
- Produces: `build_plans(project, rows, pc, prefixes, card_map, branches, all_rows=None) -> tuple[list[Plan], list[Skipped]]` (`all_rows=None` means use `rows`). Private helper `_id_index(all_rows, pc, prefixes) -> dict[tuple[str, str], set[str]]` mapping `(version, id)` → stripped platform names.

- [ ] **Step 1: failing tests** in `tests/test_planner.py` (reuse `ROW`, `CARDS`, `stella_pc`; extend `plan()` helper with `all_rows=None` and pass through). Fixtures:
```python
TEMUJIN = dict(ROW, Platform_Code_Name="raccoon-temujin", System_Board_ID="8D3C")
REFRESH = dict(ROW, Platform_Code_Name="raccoon-temujin-refresh", System_Board_ID="8D3C")
CARDS2 = {"raccoon-temujin": "STELLA-1", "raccoon-temujin-refresh": "STELLA-2", **CARDS}
# stella_pc wallpapers: use wallpaper_default="w" for these tests

def test_skip_list(): pc.skip=["sharmee"] -> no plans, reason "skipped by config"
def test_shared_id_original_has_branch(): rows [REFRESH], all_rows [TEMUJIN, REFRESH], branches {"temujin-resolute-oem"} -> reason "board ID 8d3c already used by temujin"
def test_shared_id_partial_overlap(): REFRESH with "8D3C, 8D40" -> skipped, same reason
def test_shared_id_neither_has_branch(): rows/all_rows [TEMUJIN, REFRESH] -> no plans; reasons {"shares board ID 8d3c with temujin-refresh; add one to the skip list", "shares board ID 8d3c with temujin; add one to the skip list"}
def test_skip_list_picks_original(): pc.skip=["temujin-refresh"], rows [TEMUJIN, REFRESH] -> one plan "temujin"; REFRESH "skipped by config"
def test_cancelled_rows_ignored(): all_rows has dict(TEMUJIN, Status="Cancelled") and dict(TEMUJIN, Status="Rejected. Planning") -> REFRESH planned
def test_different_release_not_shared(): other row TEMUJIN with Ubuntu_Version "24.04" -> REFRESH planned
def test_same_platform_duplicate_rows_not_shared(): rows [REFRESH, REFRESH] -> one plan
def test_index_ignores_bad_rows(): all_rows includes {"Status": "Delivered"} and dict(TEMUJIN, System_Board_ID=None) -> REFRESH planned
def test_unmatched_skip_entry_warns(): pc.skip=["raccoon-sharmee"] -> plan for sharmee plus Skipped(label="raccoon-sharmee", reason="skip list entry matches no platform")
def test_skip_entry_matching_delivered_row_no_warning(): pc.skip=["temujin"], all_rows [dict(TEMUJIN, Status="Delivered"), REFRESH], rows [REFRESH] -> no warning Skipped (and REFRESH planned, since skipped original is ignored)
```
  In `tests/test_config.py`: `test_defaults_when_file_missing` also asserts `c.projects["stella"].skip == []`.
  In `tests/test_cli.py`: `test_collect_passes_all_rows`: BOOK with sharmee In-Flight plus a Delivered `raccoon-other` row with `8D3D` whose branch `other-resolute-oem` exists (fake ls-remote output) → sharmee skipped "board ID 8d3d already used by other".
- [ ] **Step 2:** `.venv/bin/pytest -q` → the new tests FAIL (unknown kwarg / attribute).
- [ ] **Step 3:** Implement. In `_plan_row`, after the branch check: `if platform in pc.skip: raise SkipError("skipped by config")`; then for each id (sorted), for each other platform in `index[(version, id)] - {platform}` (sorted): if other in `pc.skip` continue; if `meta_branch(other, series) in branches` → raise "already used by"; else raise "shares … add one to the skip list". The index excludes cancelled/rejected rows and rows where tag/id/version is missing or `split_ids` raises. Unmatched warnings: every skip entry not among the stripped tags of `all_rows` (any status).
- [ ] **Step 4:** `.venv/bin/pytest -q` → all PASS. Live dry-run `.venv/bin/oem-meta-creator --project stella` → expected line `stella raccoon-temujin-refresh: board ID 8d3c already used by temujin` (temujin's branch exists, refresh has none), rc 0.
- [ ] **Step 5:** README: document `skip:` and the shared-ID rule. Commit `"feat: skip list and shared board ID detection"`.

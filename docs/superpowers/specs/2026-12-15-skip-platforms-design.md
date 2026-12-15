# oem-meta-creator: skip platforms — short design

## Why
Some platforms need no meta package of their own: a platform that shares a board ID with
another platform on the same Ubuntu release (e.g. stella `raccoon-temujin-refresh` and
`raccoon-temujin`, both `8D3C` on 26.04) is covered by the original's package. The user also
wants a permanent, hand-kept skip list.

## Behaviour
1. **Manual skip list** in `config.yaml`, per project, short names (same as `--platform`):
   `projects: {stella: {skip: [temujin-refresh]}}`. A listed platform is skipped with
   "skipped by config". It's checked first, before any other lookup.
   A name that matches no platform in the project's book → warning line
   "skip list entry '<name>' matches no platform".
2. **Shared board ID (automatic).** For a selected platform P, compare its IDs with the IDs of
   every *other* platform R in the same book with the same `Ubuntu_Version`, any status
   **except cancelled/rejected** (status value, lowercased, starting with `cancel` or
   `reject`, which covers `Cancelled`, `Cancel`, `Canceled`, `Rejected`, `Rejected. Planning`).
   Sharing **any** one ID counts, even if P also adds new IDs.
   - R's `<r>-<series>-oem` branch exists → skip P: "board ID <id> already used by <r>".
   - R is in the skip list → ignore R (the user picked P as the original).
   - Otherwise → skip P: "shares board ID <id> with <r>; add one to the skip list".
     (Both platforms get skipped this way until the user decides.)
   IDs are compared after the existing normalisation (`split_ids`, so `0x`/case don't matter).
3. Every skip is printed with its reason, as today.

## Decided by the user
- Shared ID always means no own package. Partial overlap still skips.
- Original = platform whose branch exists; otherwise the user decides via the skip list.
  No "first row wins".
- Ignore cancelled and rejected rows when looking for shared IDs.
- Approach A: done inside `planner.build_plans`, which gets all book rows as an extra input.

## Approaches considered
- **A (chosen):** extend `build_plans` with `all_rows` and the skip list. It already has the
  branches and the name stripping.
- B: separate filter after planning. Rejected because it would need the raw rows passed along
  anyway.
- C: skip list only. Rejected because the user wants shared IDs caught automatically.

## Changes
- `config.ProjectConfig.skip: list = []`.
- `planner.build_plans(..., all_rows: list)`: the skip list is read from `pc.skip`; it returns
  warnings as `Skipped(project, "<name>", "skip list entry matches no platform")` entries
  (my call, so they show in the existing Skipped output without a new type).
- `cli.collect` passes the full (unfiltered) book rows.
- README: document `skip:` and the shared-ID rule.

## Non-goals
- No `--skip` on the command line.

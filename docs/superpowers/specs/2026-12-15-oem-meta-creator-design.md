# oem-meta-creator — design

## Intent
Creating OEM platform meta packages by hand means reading the project book,
finding the Jira enablement card, and typing a long `pkg-<project>-meta`
command per platform. This tool derives every argument from existing sources
and runs the command for platforms that don't have a meta package yet, for
stella, somerville and sutton.

Example target command (stella, sharmee):
`pkg-stella-meta --jira STELLA-4243 -s resolute -k linux-oem-26.04a -p sharmee 8d3d -w stella-hp-wallpaper-helixpeak`

## Goals
- One CLI: `oem-meta-creator --project {stella,somerville,sutton}` (repeatable; default all).
- Select rows whose status is exactly `In-Flight` or `Planning`.
- Skip platforms whose meta branch already exists.
- Fill every argument from the book, Jira, built-in tables, or config.
- Report every skipped row with a reason.

## Non-goals
- Pushing the generated packages or branches anywhere.
- Launchpad bug handling (`--public-bug`/`--private-bug`).
- Sutton `-g` group (dropped).

## Anti-goals
- Guessing: any argument that cannot be derived means skip + reason, never a best guess.
- Creating packages by accident: dry-run is the default.

## Approaches considered
- **A. Python package, checkbox-jira-bugger layout (chosen).** Testable,
  each step is a small function, same deps/secrets as the existing tool.
- B. Single script: faster but harder to test and grow.
- C. Shell (jq/curl/git): rejected; Jira paging and tables are clumsy.

Jira reuse: **copy** the ~40 lines of Theme-card lookup from
`checkbox-jira-bugger/src/checkbox_jira_bugger/jira_project_config_generator.py`
(`JQL_ENABLE_PLATFORM_THEMES`, `fetch_enable_platform_themes`,
`is_enable_platform_summary`, component→card mapping) and the
`load_jira_secrets` reader. Chosen over importing the package (coupling) and
reading its generated JSON (staleness). The tool stays independent.

## Data sources
1. **Project book:** `https://raw.githubusercontent.com/canonical/oem-project-book/<project>/index.json`
   (private repo; fetch via `gh api repos/canonical/oem-project-book/contents/index.json?ref=<project>`
   with raw accept header, or a GitHub token). List of row dicts; keys vary per row.
2. **Existing metas:** `git ls-remote https://git.launchpad.net/~oem-solutions-engineers/pc-enablement/+git/oem-<project>-projects-meta`
   once per project. Branch name is `<platform>-<series>-oem` (e.g. `sharmee-resolute-oem`).
3. **Jira:** `https://warthogs.atlassian.net/`, project `STELLA`/`SOMERVILLE`/`SUTTON`.
   "Enable … Platform" Theme cards (status != Rejected) with exactly one component;
   component name = platform tag → card key. Secrets from `~/.config/secrets/jira_secrets.ini`.

## Per-project field mapping (shipped in default config)
| | stella | sutton | somerville |
|---|---|---|---|
| status field | `Status` | `Status` | `Stage` |
| tag field | `Platform_Code_Name` | `Canonical_Platform_Code_name` | `Platform_Tag` |
| id field | `System_Board_ID` | `BIOS_first_3_bytes` | `BIOS_ID` |
| kernel field | `Kernel_version` | `Kernel` | `Kernel_Version` |
| version field | `Ubuntu_Version` | `Ubuntu_Version` | `Ubuntu_Version` |
| wallpaper | yes (config) | no | no |

## Derivations
- **Platform (`-p`) and branch name:** tag field with the `raccoon-` prefix
  stripped (`raccoon-sharmee` → `sharmee`). Generalise: strip the first
  `<word>-` segment only if config lists it as a known prefix (`raccoon`).
- **Jira (`--jira`):** look up the full tag (e.g. `raccoon-sharmee`) and, failing that,
  the stripped name among Theme components. No match or ambiguous → skip.
- **Series (`-s`):** built-in table `24.04→noble, 26.04→resolute`.
- **Kernel (`-k`):** built-in table keyed by `(Ubuntu_Version, normalised kernel string)`,
  case-insensitive, covering OEM and HWE (e.g. `7.0-HWE` → `linux-generic-hwe-26.04`).
  Unknown key → skip with reason. Exact entries are filled in by the user (see Open items).
- **ID (positional):** lowercase; strip `0x` for somerville
  (`0x0EEC` → `0eec`); split stella values like `8F0C, 8F0D` into several positional args.
- **Wallpaper (`-w`, stella only):** config map `platform → wallpaper`, with an optional
  per-project default. `# TODO: read from index.json once the book carries it.`
  Missing → skip.
- **Dedup:** rows that produce the same `(platform, series)` are collapsed (the book has
  duplicate rows, e.g. `raccoon-medusa` twice).

## Behaviour
- Default: print a table of planned commands and skipped rows with reasons; exit 0.
- `--run`: execute the commands one by one in `--workdir`; a failed run is reported and
  the next platform continues. A summary at the end, exit non-zero if any failed. Skip when
  `<workdir>/<meta-name>` already exists locally.
- `--platform NAME` filter to act on one platform.
- `--config PATH` (default `~/.config/oem-meta-creator/config.yaml`).
- Branch check is per `(platform, series)`; an existing `-oem` branch → skip "already exists".

## Layout
`pyproject.toml`, `src/oem_meta_creator/{cli,book,branches,jira_lookup,tables,config}.py`,
`tests/` (pytest; fixtures from the real JSON snippets; Jira and git mocked).

## Facts checked against the books (2026-12-15)
- Status values match exactly: `In-Flight`/`Planning` in stella `Status` (19 rows),
  sutton `Status` (17), somerville `Stage` (84). `Ubuntu_Version` is plain `24.04`/`26.04`.
- Kernel strings seen: `7.0-OEM`, `7.3-OEM`, `7.3 OEM`, `7.3-oem`, `6.17-OEM`, `6.14-OEM`,
  `6.11-OEM`, `7.0-HWE`, `6.14-HWE`. **Normalise** = lowercase, spaces → `-`.
- IDs: stella `8F0C, 8F0D`; somerville `0x0EE7\n0x0EE8` and `0X0E06`; sutton always a
  single 3-char code (`R3Q`), passed through unchanged. **Split** on commas/whitespace,
  strip a case-insensitive `0x`, lowercase hex IDs (stella/somerville only).
- `pkg-*-meta` creates `./<meta-name>/` in the CWD (git init + debcommit) and exits 1 if
  that directory exists. So: `--workdir` (default CWD); runs in sequence there; a run
  that fails is reported and the next platform continues (each run is independent);
  summary at the end, exit non-zero if any failed. Tools are on PATH (`/usr/bin`).

## Decisions made by the designer (review these)
- Duplicate rows with the same `(platform, series)`: union their IDs if the kernel and the
  Jira card agree; if they disagree, skip with a "conflicting rows" reason.
- `--run` continues past a failed platform instead of stopping.
- Jira lookup tries the full tag first, then the stripped name.

## Left to the builder
Module boundaries, output formatting, logging.

## Kernel table (confirmed by user)
| Ubuntu | kernel (normalised) | `-k` |
|---|---|---|
| 26.04 | 7.0-oem | linux-oem-26.04a |
| 26.04 | 7.3-oem | linux-oem-26.04b |
| 26.04 | 7.0-hwe | linux-generic-hwe-26.04 |
| 24.04 | 7.0-hwe | linux-generic-hwe-24.04 |
| 24.04 | any `*-oem` | skip: "24.04 OEM kernels are out of scope" |

Anything else (e.g. 24.04 `6.14-hwe`) is skipped with "kernel not in table".
The table is a plain dict in `tables.py`; adding a line is the whole change.

# oem-meta-creator

Reads the OEM project book (`canonical/oem-project-book`, branches `stella`,
`somerville`, `sutton`), picks `In-Flight` / `Planning` platforms and builds the
`pkg-<project>-meta` command for each platform whose `<platform>-<series>-oem`
branch does not exist yet in `oem-<project>-projects-meta`.

## Install

```
python3 -m venv .venv && .venv/bin/pip install -e .
```

Needs `gh` (logged in, access to `canonical/oem-project-book`), `git`,
`pkg-{stella,somerville,sutton}-meta`, and Jira secrets in
`~/.config/secrets/jira_secrets.ini`:

```
[jira account]
jira_email = you@canonical.com
jira_apitoken = ...
```

## Usage

```
oem-meta-creator                               # dry run, all projects
oem-meta-creator --project stella --platform sharmee
oem-meta-creator --project sutton --run --workdir ~/metas
```

Without `--run` nothing is executed. Every skipped row is listed with a reason.

## Config

`~/.config/oem-meta-creator/config.yaml` (optional). Stella needs a wallpaper per
platform (TODO: read it from index.json once the book carries it):

```yaml
projects:
  stella:
    wallpapers:
      sharmee: stella-hp-wallpaper-helixpeak
    # wallpaper_default: stella-hp-wallpaper-xxx
# strip_prefixes: [raccoon, numbat]
```

### Skipping platforms

A platform that shares any board ID with another platform on the same Ubuntu
release (cancelled/rejected rows ignored) gets no meta package of its own:

- other platform's `-oem` branch exists → "board ID … already used by …"
- neither has a branch → both skipped: "shares board ID … with …; add one to the skip list"

Permanent skip list, short platform names (an entry matching no platform is reported):

```yaml
projects:
  stella:
    skip: [temujin-refresh]
```

Any per-project book field name can be overridden here too (`status_field`,
`tag_field`, `id_field`, `kernel_field`, `version_field`).

## Kernel and series mapping
Kernel and series mappings live in `src/oem_meta_creator/tables.py`.

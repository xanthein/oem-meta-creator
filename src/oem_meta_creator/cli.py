"""oem-meta-creator: create OEM platform meta packages from the project book."""
import argparse
import os
import shlex
import subprocess
import sys

from oem_meta_creator.book import fetch_book, select_rows
from oem_meta_creator.branches import existing_branches
from oem_meta_creator.config import (
    DEFAULT_CONFIG_PATH,
    DEFAULT_JIRA_SECRETS,
    load_config,
    load_jira_secrets,
)
from oem_meta_creator.jira_lookup import build_card_map, fetch_enable_platform_themes, make_jira
from oem_meta_creator.planner import Skipped, build_plans

PROJECTS = ("stella", "somerville", "sutton")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Create OEM platform meta packages for In-Flight/Planning platforms"
    )
    parser.add_argument("--project", action="append", choices=PROJECTS, default=None,
                        help="Project to process; repeatable (default: all)")
    parser.add_argument("--platform", help="Only act on this platform (e.g. sharmee)")
    parser.add_argument("--config", default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--jira-secrets", default=DEFAULT_JIRA_SECRETS)
    parser.add_argument("--workdir", default=".")
    parser.add_argument("--run", action="store_true",
                        help="Execute the commands (default: only print them)")
    args = parser.parse_args(argv)
    if not args.project:
        args.project = list(PROJECTS)
    return args


def collect(args, cfg, jira, runner=subprocess.run) -> tuple:
    plans, skipped = [], []
    for project in args.project:
        try:
            pc = cfg.projects[project]
            all_rows = fetch_book(project, runner=runner)
            rows = select_rows(all_rows, pc)
            branches = existing_branches(project, runner=runner)
            card_map = build_card_map(fetch_enable_platform_themes(jira, project))
            p, s = build_plans(project, rows, pc, cfg.strip_prefixes, card_map, branches,
                               all_rows=all_rows)
        except Exception as e:
            skipped.append(Skipped(project, "*", f"project error: {e}"))
            continue
        plans += p
        skipped += s
    return plans, skipped


def filter_platform(plans: list, platform) -> list:
    if not platform:
        return plans
    return [p for p in plans if p.platform == platform]


def run_plans(plans: list, workdir: str, runner=subprocess.run) -> tuple:
    ok, failed = [], []
    for plan in plans:
        if os.path.exists(os.path.join(workdir, plan.meta_dir())):
            failed.append(Skipped(plan.project, plan.platform, "local dir exists"))
            continue
        print(f"$ {shlex.join(plan.command())}", flush=True)
        try:
            result = runner(plan.command(), cwd=workdir)
        except OSError as e:
            failed.append(Skipped(plan.project, plan.platform, f"cannot run: {e}"))
            continue
        if result.returncode != 0:
            failed.append(Skipped(plan.project, plan.platform, f"exit {result.returncode}"))
        else:
            ok.append(plan)
    return ok, failed


def _print_skipped(title: str, skipped: list) -> None:
    if skipped:
        print(f"\n{title}:")
        for s in skipped:
            print(f"  {s.project} {s.label}: {s.reason}")


def main(argv=None) -> None:
    args = parse_args(argv)
    cfg = load_config(args.config)
    jira = make_jira(load_jira_secrets(args.jira_secrets))
    plans, skipped = collect(args, cfg, jira)
    if args.platform:
        plans = filter_platform(plans, args.platform)
        skipped = [s for s in skipped if s.label == "*" or s.label.endswith(args.platform)]

    print("Planned commands:" if plans else "Nothing to create.")
    for plan in plans:
        print(f"  {shlex.join(plan.command())}")
    _print_skipped("Skipped", skipped)
    project_error = any(s.label == "*" for s in skipped)

    if not args.run:
        if plans:
            print("\nDry run. Pass --run to execute.")
        sys.exit(1 if project_error else 0)

    ok, failed = run_plans(plans, args.workdir)
    print(f"\nCreated {len(ok)}, failed {len(failed)}.")
    _print_skipped("Failed", failed)
    sys.exit(1 if failed or project_error else 0)


if __name__ == "__main__":
    main()

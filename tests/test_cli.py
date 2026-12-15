import subprocess

from oem_meta_creator import cli
from oem_meta_creator.config import load_config
from oem_meta_creator.planner import Plan, Skipped

PLAN = Plan("stella", "sharmee", "resolute", "linux-oem-26.04a", "STELLA-4243", ("8d3d",),
            "stella-hp-wallpaper-helixpeak")
OTHER = Plan("stella", "milk", "resolute", "linux-oem-26.04a", "STELLA-1", ("8d3e",), "w")

BOOK = (
    '[{"Status": "In-Flight", "Platform_Code_Name": "raccoon-sharmee", "System_Board_ID": "8D3D",'
    ' "Kernel_version": "7.0-OEM", "Ubuntu_Version": "26.04"}]'
)


class FakeJira:
    def enhanced_jql(self, jql, fields, nextPageToken, limit):
        issue = {"key": "STELLA-4243", "fields": {"summary": "Enable Sharmee Platform",
                                                  "components": [{"name": "raccoon-sharmee"}]}}
        return {"issues": [issue], "isLast": True}


def fake_runner(argv, **kw):
    if argv[0] == "gh":
        if "ref=sutton" in argv[2]:
            raise subprocess.CalledProcessError(1, argv, stderr="boom")
        return subprocess.CompletedProcess(argv, 0, stdout=BOOK, stderr="")
    return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")


def test_project_fetch_failure_continues(tmp_path):
    cfg = load_config(str(tmp_path / "none.yaml"))
    cfg.projects["stella"].wallpapers = {"sharmee": "w"}
    args = cli.parse_args(["--project", "stella", "--project", "sutton"])
    plans, skipped = cli.collect(args, cfg, FakeJira(), runner=fake_runner)
    assert [p.platform for p in plans] == ["sharmee"]
    assert any(s.project == "sutton" and s.label == "*" and "project error" in s.reason
               for s in skipped)


def test_run_skips_existing_dir(tmp_path):
    (tmp_path / "oem-stella-sharmee-meta").mkdir()

    def boom(*a, **kw):
        raise AssertionError("runner must not be called")

    ok, failed = cli.run_plans([PLAN], str(tmp_path), runner=boom)
    assert ok == [] and failed[0].reason == "local dir exists"


def test_run_continues_after_failure(tmp_path):
    codes = iter([1, 0])
    seen = []

    def runner(argv, cwd):
        seen.append((argv, cwd))
        return subprocess.CompletedProcess(argv, next(codes))

    ok, failed = cli.run_plans([PLAN, OTHER], str(tmp_path), runner=runner)
    assert ok == [OTHER]
    assert failed == [Skipped("stella", "sharmee", "exit 1")]
    assert seen[0][1] == str(tmp_path)


def test_dry_run_default_does_not_execute(capsys, monkeypatch):
    monkeypatch.setattr(cli, "make_jira", lambda secrets: None)
    monkeypatch.setattr(cli, "load_jira_secrets", lambda path: None)
    monkeypatch.setattr(cli, "collect", lambda args, cfg, jira: ([PLAN], []))

    def never(*a, **kw):
        raise AssertionError("must not run")

    monkeypatch.setattr(cli, "run_plans", never)
    try:
        cli.main([])
    except SystemExit as e:
        assert e.code == 0
    assert "pkg-stella-meta --jira STELLA-4243" in capsys.readouterr().out


def test_platform_filter():
    args = cli.parse_args(["--platform", "sharmee"])
    assert cli.filter_platform([PLAN, OTHER], args.platform) == [PLAN]
    assert cli.filter_platform([PLAN, OTHER], None) == [PLAN, OTHER]


def test_run_missing_tool_continues(tmp_path):
    def runner(argv, cwd):
        if argv[0] == "pkg-stella-meta" and "sharmee" in argv:
            raise FileNotFoundError(argv[0])
        return subprocess.CompletedProcess(argv, 0)

    ok, failed = cli.run_plans([PLAN, OTHER], str(tmp_path), runner=runner)
    assert ok == [OTHER]
    assert failed[0].reason.startswith("cannot run")


def test_collect_passes_all_rows(tmp_path):
    book = (
        '[{"Status": "In-Flight", "Platform_Code_Name": "raccoon-sharmee", "System_Board_ID": "8D3D",'
        ' "Kernel_version": "7.0-OEM", "Ubuntu_Version": "26.04"},'
        ' {"Status": "Delivered", "Platform_Code_Name": "raccoon-other", "System_Board_ID": "8D3D",'
        ' "Kernel_version": "7.0-OEM", "Ubuntu_Version": "26.04"}]'
    )

    def runner(argv, **kw):
        if argv[0] == "gh":
            return subprocess.CompletedProcess(argv, 0, stdout=book, stderr="")
        return subprocess.CompletedProcess(argv, 0, stdout="x\trefs/heads/other-resolute-oem\n",
                                           stderr="")

    cfg = load_config(str(tmp_path / "none.yaml"))
    cfg.projects["stella"].wallpapers = {"sharmee": "w"}
    args = cli.parse_args(["--project", "stella"])
    plans, skipped = cli.collect(args, cfg, FakeJira(), runner=runner)
    assert plans == []
    assert [s.reason for s in skipped] == ["board ID 8d3d already used by other"]

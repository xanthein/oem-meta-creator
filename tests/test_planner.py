import copy

from oem_meta_creator.config import DEFAULT_PROJECTS
from oem_meta_creator.planner import build_plans

ROW = {
    "Status": "In-Flight",
    "Platform_Code_Name": "raccoon-sharmee",
    "System_Board_ID": "8D3D",
    "Kernel_version": "7.0-OEM",
    "Ubuntu_Version": "26.04",
}
CARDS = {"raccoon-sharmee": "STELLA-4243"}


def stella_pc(wallpapers=None):
    pc = copy.deepcopy(DEFAULT_PROJECTS["stella"])
    pc.wallpapers = {"sharmee": "stella-hp-wallpaper-helixpeak"} if wallpapers is None else wallpapers
    return pc


def plan(rows, pc=None, cards=CARDS, branches=frozenset(), project="stella"):
    return build_plans(project, rows, pc or stella_pc(), ["raccoon"], cards, set(branches))


def test_sharmee_command():
    plans, skipped = plan([ROW])
    assert skipped == []
    assert plans[0].command() == [
        "pkg-stella-meta", "--jira", "STELLA-4243", "-s", "resolute",
        "-k", "linux-oem-26.04a", "-p", "sharmee", "8d3d",
        "-w", "stella-hp-wallpaper-helixpeak",
    ]
    assert plans[0].meta_dir() == "oem-stella-sharmee-meta"


def test_existing_branch_skipped():
    plans, skipped = plan([ROW], branches={"sharmee-resolute-oem"})
    assert plans == []
    assert "already exists" in skipped[0].reason


def test_existing_branch_reported_before_missing_wallpaper():
    plans, skipped = plan([ROW], pc=stella_pc(wallpapers={}), branches={"sharmee-resolute-oem"})
    assert plans == []
    assert "already exists" in skipped[0].reason


def test_missing_fields_skip():
    row = {k: v for k, v in ROW.items() if k != "System_Board_ID"}
    plans, skipped = plan([row])
    assert plans == []
    assert skipped[0].reason == "missing System_Board_ID"
    assert skipped[0].label == "raccoon-sharmee"


def test_missing_tag_uses_platform_label():
    row = {k: v for k, v in ROW.items() if k != "Platform_Code_Name"}
    row["Platform"] = "HP Thing"
    _, skipped = plan([row])
    assert (skipped[0].label, skipped[0].reason) == ("HP Thing", "missing Platform_Code_Name")


def test_no_wallpaper_skip():
    plans, skipped = plan([ROW], pc=stella_pc(wallpapers={}))
    assert plans == []
    assert skipped[0].reason.startswith("no wallpaper")


def test_unknown_kernel_skip():
    plans, skipped = plan([dict(ROW, Kernel_version="6.17-OEM", Ubuntu_Version="24.04")])
    assert plans == []
    assert skipped[0].reason == "24.04 OEM kernels are out of scope"


def test_duplicate_rows_union():
    rows = [ROW, dict(ROW, System_Board_ID="8D3D, 8D3F")]
    plans, skipped = plan(rows)
    assert skipped == []
    assert plans[0].ids == ("8d3d", "8d3f")


def test_duplicate_conflict():
    rows = [ROW, dict(ROW, Kernel_version="7.3-OEM")]
    plans, skipped = plan(rows)
    assert plans == []
    assert len(skipped) == 1 and skipped[0].reason == "conflicting rows"


def test_sutton_no_wallpaper_no_hex():
    row = {
        "Status": "Planning",
        "Canonical_Platform_Code_name": "raccoon-ediwell",
        "BIOS_first_3_bytes": "R3Q",
        "Kernel": "7.3 OEM",
        "Ubuntu_Version": "26.04",
    }
    plans, skipped = plan(
        [row], pc=DEFAULT_PROJECTS["sutton"], cards={"raccoon-ediwell": "SUTTON-1"}, project="sutton"
    )
    assert skipped == []
    cmd = plans[0].command()
    assert cmd[0] == "pkg-sutton-meta"
    assert cmd[-3:] == ["-p", "ediwell", "R3Q"]
    assert "-w" not in cmd


def test_non_string_values_do_not_crash():
    plans, skipped = plan([dict(ROW, Ubuntu_Version=26.04)])
    assert skipped == []
    assert plans[0].series == "resolute"


def test_partial_group_skipped_when_sibling_row_skipped():
    rows = [ROW, dict(ROW, System_Board_ID="8D3F", Kernel_version="9.9-OEM")]
    plans, skipped = plan(rows)
    assert plans == []
    assert any(s.reason == "other rows for sharmee were skipped" for s in skipped)

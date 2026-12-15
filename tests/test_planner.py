import copy
from oem_meta_creator.config import load_config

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


def plan(rows, pc=None, cards=CARDS, branches=frozenset(), project="stella", all_rows=None):
    return build_plans(project, rows, pc or stella_pc(), ["raccoon"], cards, set(branches),
                       all_rows=all_rows)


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


TEMUJIN = dict(ROW, Platform_Code_Name="raccoon-temujin", System_Board_ID="8D3C")
REFRESH = dict(ROW, Platform_Code_Name="raccoon-temujin-refresh", System_Board_ID="8D3C")
CARDS2 = {"raccoon-temujin": "STELLA-1", "raccoon-temujin-refresh": "STELLA-2", **CARDS}


def default_pc(skip=()):
    pc = stella_pc(wallpapers={})
    pc.wallpaper_default = "w"
    pc.skip = list(skip)
    return pc


def reasons(skipped):
    return {s.reason for s in skipped}


def test_skip_list():
    plans, skipped = plan([ROW], pc=default_pc(skip=["sharmee"]))
    assert plans == []
    assert reasons(skipped) == {"skipped by config"}


def test_shared_id_original_has_branch():
    plans, skipped = plan([REFRESH], pc=default_pc(), cards=CARDS2,
                          all_rows=[TEMUJIN, REFRESH], branches={"temujin-resolute-oem"})
    assert plans == []
    assert reasons(skipped) == {"board ID 8d3c already used by temujin"}


def test_shared_id_partial_overlap():
    refresh = dict(REFRESH, System_Board_ID="8D3C, 8D40")
    plans, skipped = plan([refresh], pc=default_pc(), cards=CARDS2,
                          all_rows=[TEMUJIN, refresh], branches={"temujin-resolute-oem"})
    assert plans == []
    assert reasons(skipped) == {"board ID 8d3c already used by temujin"}


def test_shared_id_neither_has_branch():
    plans, skipped = plan([TEMUJIN, REFRESH], pc=default_pc(), cards=CARDS2,
                          all_rows=[TEMUJIN, REFRESH])
    assert plans == []
    assert reasons(skipped) == {
        "shares board ID 8d3c with temujin-refresh; add one to the skip list",
        "shares board ID 8d3c with temujin; add one to the skip list",
    }


def test_skip_list_picks_original():
    plans, skipped = plan([TEMUJIN, REFRESH], pc=default_pc(skip=["temujin-refresh"]),
                          cards=CARDS2, all_rows=[TEMUJIN, REFRESH])
    assert [p.platform for p in plans] == ["temujin"]
    assert reasons(skipped) == {"skipped by config"}


def test_cancelled_rows_ignored():
    others = [dict(TEMUJIN, Status="Cancelled"), dict(TEMUJIN, Status="Rejected. Planning")]
    plans, skipped = plan([REFRESH], pc=default_pc(), cards=CARDS2, all_rows=others + [REFRESH])
    assert skipped == []
    assert [p.platform for p in plans] == ["temujin-refresh"]


def test_different_release_not_shared():
    other = dict(TEMUJIN, Ubuntu_Version="24.04")
    plans, skipped = plan([REFRESH], pc=default_pc(), cards=CARDS2, all_rows=[other, REFRESH],
                          branches={"temujin-noble-oem"})
    assert skipped == []
    assert len(plans) == 1


def test_same_platform_duplicate_rows_not_shared():
    plans, skipped = plan([REFRESH, REFRESH], pc=default_pc(), cards=CARDS2)
    assert skipped == []
    assert len(plans) == 1


def test_index_ignores_bad_rows():
    bad = [{"Status": "Delivered"}, dict(TEMUJIN, System_Board_ID=None)]
    plans, skipped = plan([REFRESH], pc=default_pc(), cards=CARDS2, all_rows=bad + [REFRESH])
    assert skipped == []
    assert len(plans) == 1


def test_unmatched_skip_entry_warns():
    plans, skipped = plan([ROW], pc=default_pc(skip=["raccoon-sharmee"]))
    assert [p.platform for p in plans] == ["sharmee"]
    assert [(s.label, s.reason) for s in skipped] == [
        ("raccoon-sharmee", "skip list entry matches no platform")
    ]


def test_skip_entry_matching_delivered_row_no_warning():
    plans, skipped = plan([REFRESH], pc=default_pc(skip=["temujin"]), cards=CARDS2,
                          all_rows=[dict(TEMUJIN, Status="Delivered"), REFRESH])
    assert skipped == []
    assert [p.platform for p in plans] == ["temujin-refresh"]


def test_numbat_and_raccoon_same_platform_not_shared():
    released = dict(REFRESH, Status="Released", Platform_Code_Name="numbat-marshal")
    current = dict(REFRESH, Platform_Code_Name="raccoon-marshal")
    pc = default_pc()
    plans, skipped = build_plans("stella", [current], pc, load_config("/nonexistent").strip_prefixes,
                                 {"raccoon-marshal": "STELLA-9"}, set(),
                                 all_rows=[released, current])
    assert skipped == []
    assert [p.platform for p in plans] == ["marshal"]

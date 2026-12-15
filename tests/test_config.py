import pytest

from oem_meta_creator.config import load_config, load_jira_secrets


def test_defaults_when_file_missing(tmp_path):
    c = load_config(str(tmp_path / "nope.yaml"))
    assert c.projects["somerville"].status_field == "Stage"
    assert c.projects["somerville"].tag_field == "Platform_Tag"
    assert c.projects["sutton"].hex_ids is False
    assert c.projects["stella"].wallpaper is True
    assert c.strip_prefixes == ["raccoon", "numbat"]
    assert c.projects["stella"].skip == []


def test_yaml_overrides_wallpaper(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text(
        "projects:\n  stella:\n    wallpapers:\n      sharmee: stella-hp-wallpaper-helixpeak\n"
    )
    c = load_config(str(p))
    assert c.projects["stella"].wallpapers == {"sharmee": "stella-hp-wallpaper-helixpeak"}
    assert c.projects["stella"].tag_field == "Platform_Code_Name"


def test_load_jira_secrets(tmp_path):
    p = tmp_path / "s.ini"
    p.write_text("[jira account]\njira_email = a@b.c\njira_apitoken = tok\n")
    s = load_jira_secrets(str(p))
    assert (s.jira_email, s.jira_apitoken) == ("a@b.c", "tok")
    with pytest.raises(FileNotFoundError):
        load_jira_secrets(str(tmp_path / "missing.ini"))

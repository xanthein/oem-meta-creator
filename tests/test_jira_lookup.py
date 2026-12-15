import pytest

from oem_meta_creator.jira_lookup import build_card_map, fetch_enable_platform_themes, find_card
from oem_meta_creator.tables import SkipError


def issue(key, summary, comps):
    return {"key": key, "fields": {"summary": summary, "components": [{"name": c} for c in comps]}}


def test_build_card_map_filters():
    m = build_card_map([
        issue("STELLA-4243", "Enable Sharmee Platform", ["raccoon-sharmee"]),
        issue("STELLA-1", "Enable thing", ["x"]),
        issue("STELLA-2", "Enable A Platform", ["a", "b"]),
    ])
    assert m == {"raccoon-sharmee": "STELLA-4243"}


def test_ambiguous_component():
    m = build_card_map([issue("S-1", "Enable A Platform", ["a"]), issue("S-2", "Enable A2 Platform", ["a"])])
    with pytest.raises(SkipError, match="ambiguous"):
        find_card(m, "a", "a")


def test_find_card_falls_back_to_stripped():
    assert find_card({"sharmee": "STELLA-4243"}, "raccoon-sharmee", "sharmee") == "STELLA-4243"
    with pytest.raises(SkipError, match="no Jira card"):
        find_card({}, "raccoon-x", "x")


class FakeJira:
    def __init__(self):
        self.jqls = []

    def enhanced_jql(self, jql, fields, nextPageToken, limit):
        self.jqls.append(jql)
        if nextPageToken is None:
            return {"issues": [{"key": "A"}], "nextPageToken": "t", "isLast": False}
        return {"issues": [{"key": "B"}], "isLast": True}


def test_fetch_pages():
    j = FakeJira()
    assert [i["key"] for i in fetch_enable_platform_themes(j, "stella")] == ["A", "B"]
    assert 'project = "STELLA"' in j.jqls[0]

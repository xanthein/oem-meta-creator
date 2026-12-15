"""Find a platform's "Enable ... Platform" Theme card in Jira.

Lookup logic copied from checkbox-jira-bugger's jira_project_config_generator.py.
"""
import re

from oem_meta_creator.config import JiraSecrets
from oem_meta_creator.tables import SkipError

JIRA_URL = "https://warthogs.atlassian.net/"
JQL_ENABLE_PLATFORM_THEMES = (
    'project = "{project}" AND issuetype = Theme AND status != "Rejected" '
    'AND summary ~ "Enable" ORDER BY key'
)
PAGE_SIZE = 50

_ENABLE_PLATFORM_RE = re.compile(r"^enable\b.*\bplatform$", re.IGNORECASE)


def is_enable_platform_summary(summary) -> bool:
    return bool(_ENABLE_PLATFORM_RE.match(summary.strip()))


def fetch_enable_platform_themes(jira, project) -> list:
    jql = JQL_ENABLE_PLATFORM_THEMES.format(project=project.upper())
    issues = []
    token = None
    while True:
        page = jira.enhanced_jql(
            jql, fields="summary,components", nextPageToken=token, limit=PAGE_SIZE
        )
        issues.extend(page.get("issues", []))
        token = page.get("nextPageToken")
        if page.get("isLast", True) or not token:
            return issues


def build_card_map(issues: list) -> dict:
    """Map component name → card key; a component claimed by 2+ cards maps to None."""
    cards = {}
    for issue in issues:
        fields = issue.get("fields", {})
        if not is_enable_platform_summary(fields.get("summary") or ""):
            continue
        components = [c["name"] for c in fields.get("components") or []]
        if len(components) != 1:
            continue
        component = components[0]
        cards[component] = None if component in cards else issue["key"]
    return cards


def find_card(card_map: dict, tag: str, platform: str) -> str:
    for name in (tag, platform):
        if name in card_map:
            if card_map[name] is None:
                raise SkipError(f"ambiguous Jira card for {name}")
            return card_map[name]
    raise SkipError(f"no Jira card for {tag}")


def make_jira(secrets: JiraSecrets):
    from atlassian import Jira

    return Jira(
        url=JIRA_URL,
        username=secrets.jira_email,
        password=secrets.jira_apitoken,
        cloud=True,
        api_version=2,
    )

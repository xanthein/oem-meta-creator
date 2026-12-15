"""Tool configuration (per-project book fields, wallpapers) and Jira secrets."""
import configparser
import copy
import os
from dataclasses import dataclass, field, fields

import yaml

DEFAULT_CONFIG_PATH = "~/.config/oem-meta-creator/config.yaml"
DEFAULT_JIRA_SECRETS = "~/.config/secrets/jira_secrets.ini"


@dataclass
class ProjectConfig:
    status_field: str
    tag_field: str
    id_field: str
    kernel_field: str
    version_field: str = "Ubuntu_Version"
    hex_ids: bool = True
    wallpaper: bool = False
    # TODO: read wallpaper from index.json once the book carries it.
    wallpapers: dict = field(default_factory=dict)
    wallpaper_default: str | None = None
    skip: list = field(default_factory=list)


@dataclass
class Config:
    projects: dict
    strip_prefixes: list


DEFAULT_PROJECTS = {
    "stella": ProjectConfig(
        status_field="Status",
        tag_field="Platform_Code_Name",
        id_field="System_Board_ID",
        kernel_field="Kernel_version",
        wallpaper=True,
    ),
    "sutton": ProjectConfig(
        status_field="Status",
        tag_field="Canonical_Platform_Code_name",
        id_field="BIOS_first_3_bytes",
        kernel_field="Kernel",
        hex_ids=False,
    ),
    "somerville": ProjectConfig(
        status_field="Stage",
        tag_field="Platform_Tag",
        id_field="BIOS_ID",
        kernel_field="Kernel_Version",
    ),
}
DEFAULT_STRIP_PREFIXES = ["raccoon", "numbat"]


def load_config(path: str) -> Config:
    projects = copy.deepcopy(DEFAULT_PROJECTS)
    strip_prefixes = list(DEFAULT_STRIP_PREFIXES)
    path = os.path.expanduser(path)
    if os.path.exists(path):
        with open(path) as f:
            data = yaml.safe_load(f) or {}
        strip_prefixes = data.get("strip_prefixes", strip_prefixes)
        known = {f.name for f in fields(ProjectConfig)}
        for name, overrides in (data.get("projects") or {}).items():
            if name not in projects:
                raise ValueError(f"Unknown project in config: {name}")
            for key, value in (overrides or {}).items():
                if key not in known:
                    raise ValueError(f"Unknown key '{key}' for project {name}")
                setattr(projects[name], key, value)
    return Config(projects=projects, strip_prefixes=strip_prefixes)


@dataclass
class JiraSecrets:
    jira_email: str
    jira_apitoken: str


def load_jira_secrets(path: str) -> JiraSecrets:
    parser = configparser.ConfigParser()
    if not parser.read(os.path.expanduser(path)):
        raise FileNotFoundError(f"Could not read jira secrets file: {path}")
    return JiraSecrets(
        jira_email=parser["jira account"]["jira_email"],
        jira_apitoken=parser["jira account"]["jira_apitoken"],
    )

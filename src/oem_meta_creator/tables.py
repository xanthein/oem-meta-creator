"""Built-in Ubuntu version → series and kernel → kernel meta tables."""
import re


class SkipError(Exception):
    """A row cannot be turned into a command; the message is the reason."""


SERIES = {
    "24.04": "noble",
    "26.04": "resolute",
}

KERNELS = {
    ("26.04", "7.0-oem"): "linux-oem-26.04a",
    ("26.04", "7.3-oem"): "linux-oem-26.04b",
    ("26.04", "7.0-hwe"): "linux-generic-hwe-26.04",
    ("24.04", "7.0-hwe"): "linux-generic-hwe-24.04",
}


def normalise_kernel(raw: str) -> str:
    return re.sub(r"\s+", "-", raw.strip().lower())


def resolve_series(version: str) -> str:
    try:
        return SERIES[version.strip()]
    except KeyError:
        raise SkipError(f"unknown Ubuntu version {version}") from None


def resolve_kernel(version: str, raw: str) -> str:
    version = version.strip()
    kernel = normalise_kernel(raw)
    if version == "24.04" and kernel.endswith("-oem"):
        raise SkipError("24.04 OEM kernels are out of scope")
    try:
        return KERNELS[(version, kernel)]
    except KeyError:
        raise SkipError(f"kernel not in table: {version} {kernel}") from None

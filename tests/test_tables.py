import pytest

from oem_meta_creator.tables import SkipError, normalise_kernel, resolve_kernel, resolve_series


@pytest.mark.parametrize(
    "raw,exp", [("7.3 OEM", "7.3-oem"), ("7.3-oem", "7.3-oem"), (" 7.0-HWE ", "7.0-hwe")]
)
def test_normalise_kernel(raw, exp):
    assert normalise_kernel(raw) == exp


def test_resolve_kernel_table():
    assert resolve_kernel("26.04", "7.0-OEM") == "linux-oem-26.04a"
    assert resolve_kernel("26.04", "7.3 OEM") == "linux-oem-26.04b"
    assert resolve_kernel("26.04", "7.0-HWE") == "linux-generic-hwe-26.04"
    assert resolve_kernel("24.04", "7.0-HWE") == "linux-generic-hwe-24.04"


def test_resolve_kernel_2404_oem_out_of_scope():
    with pytest.raises(SkipError, match="24.04 OEM kernels are out of scope"):
        resolve_kernel("24.04", "6.17-OEM")


def test_resolve_kernel_unknown():
    with pytest.raises(SkipError, match="kernel not in table"):
        resolve_kernel("24.04", "6.14-HWE")


def test_resolve_series():
    assert resolve_series("26.04") == "resolute"
    with pytest.raises(SkipError):
        resolve_series("22.04")

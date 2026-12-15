import subprocess

from oem_meta_creator.branches import existing_branches, meta_branch


def test_existing_branches():
    calls = []

    def runner(argv, **kw):
        calls.append(argv)
        out = "abc\trefs/heads/sharmee-resolute-oem\ndef\trefs/heads/x-noble-ubuntu\n"
        return subprocess.CompletedProcess(argv, 0, stdout=out, stderr="")

    assert existing_branches("stella", runner=runner) == {"sharmee-resolute-oem", "x-noble-ubuntu"}
    assert any("oem-stella-projects-meta" in a for a in calls[0])


def test_meta_branch():
    assert meta_branch("sharmee", "resolute") == "sharmee-resolute-oem"

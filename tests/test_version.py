"""pyproject.toml, __init__.py and the top of CHANGELOG.md name the same version; on a release, so does the tag.
python tests/test_version.py --notes v2.0.0 prints that version's changelog section (the release notes)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()


def versions():
    py = re.search(r'^version = "([^"]+)"', read("pyproject.toml"), re.M).group(1)
    init = re.search(r'__version__ = "([^"]+)"', read("__init__.py")).group(1)
    log = re.search(r"^## \[?v?([0-9][^\] ]*)", read("CHANGELOG.md"), re.M).group(1)
    return py, init, log


def test_versions_agree():
    py, init, log = versions()
    assert py == init == log, (py, init, log)
    tag = os.environ.get("RELEASE_TAG")
    if tag:
        assert tag == "v" + py, (tag, py)


def notes(tag):
    text = read("CHANGELOG.md")
    m = re.search(rf"^## \[?{re.escape(tag.lstrip('v'))}\]?.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""


if __name__ == "__main__":
    if sys.argv[1:2] == ["--notes"]:
        print(notes(sys.argv[2]))
    else:
        test_versions_agree()
        print("ok", versions())

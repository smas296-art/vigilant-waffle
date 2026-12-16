"""The version number is the same in pyproject.toml, __init__.py and CHANGELOG.md, and is semantic versioning.
Runs without ComfyUI:  python tests/test_version.py
In the release workflow RELEASE_TAG (v1.2.3) must equal it too; --notes v1.2.3 prints that version's changelog section."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(-[0-9A-Za-z.-]+)?")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def pyproject_version():  # (no tomllib on Python 3.10)
    m = re.search(r'^\[project\][^\[]*?^version\s*=\s*"([^"]+)"', read("pyproject.toml"), re.M | re.S)
    return m.group(1) if m else None


def init_version():
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', read("__init__.py"), re.M)
    return m.group(1) if m else None


def changelog_versions():
    return re.findall(r"^## \[(\d[^\]]*)\] - \d{4}-\d{2}-\d{2}$", read("CHANGELOG.md"), re.M)


def notes(version):
    text = read("CHANGELOG.md")
    m = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|^\[[^\]]+\]: |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else None


def test_the_three_places_agree_and_are_semver():
    v = pyproject_version()
    assert v and SEMVER.fullmatch(v), v
    assert init_version() == v, (init_version(), v)
    assert changelog_versions() and changelog_versions()[0] == v, (changelog_versions(), v)


def test_the_loaded_package_reports_it():
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    from _load import load_package
    assert load_package().__version__ == pyproject_version()


def test_changelog_versions_go_down_and_each_has_a_link():
    vs = changelog_versions()
    key = [tuple(int(x) for x in SEMVER.match(v).groups()[:3]) for v in vs]
    assert key == sorted(key, reverse=True) and len(set(key)) == len(key), vs
    text = read("CHANGELOG.md")
    assert "## [Unreleased]" in text
    for v in vs:
        assert f"\n[{v}]: " in text, v
        assert notes(v), v


def test_a_release_tag_matches():
    tag = os.environ.get("RELEASE_TAG")
    if tag:
        assert tag == "v" + pyproject_version(), (tag, pyproject_version())


if __name__ == "__main__":
    if sys.argv[1:2] == ["--notes"]:
        out = notes(sys.argv[2].lstrip("v"))
        if not out:
            sys.exit(f"CHANGELOG.md has no section for {sys.argv[2]}")
        print(out)
        sys.exit(0)
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")

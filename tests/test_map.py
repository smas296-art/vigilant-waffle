"""The map for agents (AGENTS.md, docs/map/) stays true to the repository it describes. Runs without ComfyUI:
    python tests/test_map.py

The map is small on purpose: it routes, and it cites the code instead of repeating it. So the way it goes wrong is a name
that stopped being true: a file that moved, a function that was renamed, a heading that was reworded, a generated file or
a top-level folder that nobody added. Each test below fails on one of those.

In the map a path in backticks is counted from the repository root, `file::name` cites a definition in that file, and a
markdown link is counted from the page it is on."""
import glob
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY = "AGENTS.md"
POINTER = "CLAUDE.md"  # Claude Code reads this name first; it holds one line that sends it to the entry file
NAMES = "docs/map/CONTEXT.md"
EFFECTS = "docs/map/effects.md"
PAGES = (ENTRY, NAMES, EFFECTS)
MAX_ENTRY_LINES = 60  # the entry file routes; anything more belongs on a page it points at
MAX_STEP_CHARS = 28000  # what one task reads: about 8,000 tokens at three and a half characters a token
SECTIONS_A_TASK_READS = 3  # of the effects page: "often one, sometimes two or three"
EXTENSIONS = (".py", ".md", ".json", ".html", ".js", ".yml", ".sh", ".toml")
# in backticks and shaped like a path, but on a user's machine and not in this repository
OUTSIDE = {"h3_prompt_builder_characters.json"}
PACK_OUTPUTS = ("prompt_options.json", "docs/options/")  # what tools/build_packs.py writes (its docstring)
NOTATION = "file::name"  # how the pages explain a citation; the one that cites nothing

FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.M | re.S)
TICK = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t]*$", re.M)


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def prose(name):
    """A page without its fenced code blocks."""
    return FENCE.sub("", read(name))


def is_path(word):
    """A backticked word that names something in the repository: it has a folder in it or ends like a file. A route
    (/h3pb/config), a message (h3pb:init), a placeholder (ref_image_{n-1}) and a setting (a=b) are not paths."""
    if word in OUTSIDE or word.startswith(("/", "-", "http")) or re.search(r"[{}<>()=,;:|\"'…]", word):
        return False
    return "/" in word or word.endswith(EXTENSIONS)


def cited(name):
    """-> (paths, citations) a page names in backticks; a citation is (path, [names defined in that file])."""
    paths, cites = [], []
    for tick in TICK.findall(prose(name)):
        for word in tick.split():
            if word == NOTATION:
                continue
            if "::" in word:
                path, _, names = word.partition("::")
                cites.append((path, names.split(".")))
                paths.append(path)
            elif is_path(word):
                paths.append(word)
    return paths, cites


def defines(text, name):
    """The file defines `name`: a def, a class, a function, an assignment or a JSON key."""
    n = re.escape(name)
    return re.search(rf'(?:\b(?:def|class|function)\s+{n}\b|(?<![A-Za-z0-9_$.]){n}\s*=(?!=)|"{n}"\s*:)', text) is not None


def slug(heading):
    """The anchor GitHub gives a heading."""
    return re.sub(r"[^a-z0-9 _-]", "", heading.lower()).replace(" ", "-")


def section(name, title):
    """The text under the heading that starts with `title`, up to the next heading of the same level."""
    m = re.search(rf"^(#+)[ \t]+{re.escape(title)}[^\n]*\n(.*?)(?=^\1[ \t]|\Z)", read(name), re.M | re.S)
    assert m, f'{name} has no heading that starts "{title}"'
    return m.group(2)


def tracked_top_level():
    """The files and folders git tracks at the top of the repository, or None where git cannot say."""
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0 or not out.stdout.strip():
        return None
    return sorted({line.split("/")[0] for line in out.stdout.splitlines() if line})


def test_the_entry_file_is_short_and_says_where_it_is():
    lines = read(ENTRY).splitlines()
    assert lines and lines[0].startswith("# "), lines[:1]
    assert len(lines) <= MAX_ENTRY_LINES, f"{ENTRY} has {len(lines)} lines; it routes, so move the rest to a page it points at"
    for page in PAGES[1:]:
        assert f"({page})" in read(ENTRY), f"{ENTRY} does not link {page}"


def test_claude_code_is_sent_to_the_entry_file_and_nowhere_else():
    """With a CLAUDE.md in the folder Claude Code reads only that file, so it has to import the entry file. One line: a
    rule written here as well would be a second copy, and Codex and the other tools would never see it."""
    assert os.path.isfile(os.path.join(ROOT, POINTER)), f"{POINTER} is missing, so some versions of Claude Code never read {ENTRY}"
    lines = read(POINTER).splitlines()
    assert lines == [f"@{ENTRY}"], f"{POINTER} is the one line @{ENTRY}; put the rule in {ENTRY} or on a page it points at, not here: {lines[:3]}"


def test_every_path_the_map_names_exists():
    for page in PAGES:
        paths, _ = cited(page)
        assert paths, f"{page} names no path at all"
        for p in paths:
            hits = glob.glob(os.path.join(ROOT, p.rstrip("/")))
            assert hits, f"{page} names `{p}`, which is not in the repository"
            if p.endswith("/"):
                assert all(os.path.isdir(h) for h in hits), f"{page} names `{p}` as a folder, and it is a file"


def test_every_name_the_map_cites_is_defined_in_its_file():
    n = 0
    for page in PAGES:
        for path, names in cited(page)[1]:
            assert os.path.isfile(os.path.join(ROOT, path)), f"{page} cites `{path}`, which is not a file"
            text = read(path)
            for name in names:
                assert defines(text, name), f"{page} cites `{path}::{'.'.join(names)}`, and {path} no longer defines {name}"
                n += 1
    assert n >= 10, f"only {n} cited names were checked; has the map stopped citing the code?"


def test_every_link_lands_on_a_file_and_on_a_heading_that_is_there():
    for page in PAGES:
        here = os.path.dirname(os.path.join(ROOT, page))
        for target in LINK.findall(prose(page)):
            if re.match(r"[a-z]+:", target) or target.startswith("#"):
                continue
            path, _, anchor = target.partition("#")
            full = os.path.normpath(os.path.join(here, path))
            assert os.path.exists(full), f"{page} links {target}, which is not there"
            if anchor:
                with open(full, encoding="utf-8") as f:
                    slugs = {slug(h) for h in HEADING.findall(FENCE.sub("", f.read()))}
                assert anchor in slugs, f"{page} links {target}, and {path} has no heading for #{anchor}"


def test_every_generated_file_is_on_the_map():
    """What CI rebuilds and compares (.github/workflows/tests.yml) and what tools/build_packs.py writes."""
    m = re.search(r"git diff --exit-code -- (.+)", read(".github/workflows/tests.yml"))
    assert m, "the workflow no longer compares the generated files with git diff"
    listed = section(NAMES, "Generated")
    for path in m.group(1).split() + list(PACK_OUTPUTS):
        assert f"`{path}`" in listed, f"{path} is generated, and {NAMES} does not list it under Generated"


def test_every_top_level_file_and_folder_is_on_the_map():
    top = tracked_top_level()
    if top is None:  # not a git checkout (a downloaded copy): nothing to compare with
        return
    where = section(ENTRY, "Where things live")
    named = {word.rstrip("/").split("/")[0] for tick in TICK.findall(where) for word in tick.replace(",", " ").split()}
    missing = [t for t in top if t not in named and t not in (ENTRY, POINTER) and not t.startswith(".git")]
    assert not missing, f'{ENTRY}, "Where things live", does not name: {", ".join(missing)}'


def test_the_map_counts_the_wordings_the_code_has():
    """The map says "wording 1 to N" in words, and N is h3_core.py's WORDING_MAX."""
    m = re.search(r"^WORDING_MAX = (\d+)", read("h3_core.py"), re.M)
    assert m, "h3_core.py no longer sets WORDING_MAX to a number at the start of a line"
    said = [(page, n) for page in PAGES for n in re.findall(r"\bwordings? 1 to (\d+)", prose(page))]
    assert said, 'the map no longer says "wording 1 to N" anywhere'
    for page, n in said:
        assert n == m.group(1), f'{page} says "wording 1 to {n}", and h3_core.py::WORDING_MAX is {m.group(1)}'


def step_size():
    """The characters one task reads: the entry file, the names page, the top of the effects page and its sections of that
    page, taken as the largest ones."""
    top, *sections = re.split(r"^## ", read(EFFECTS), flags=re.M)
    return len(read(ENTRY)) + len(read(NAMES)) + len(top) + sum(sorted(map(len, sections), reverse=True)[:SECTIONS_A_TASK_READS])


def test_what_one_task_reads_fits_in_one_go():
    n = step_size()
    assert n <= MAX_STEP_CHARS, f"one task reads {n} characters of the map (limit {MAX_STEP_CHARS}): it cites the code, it does not repeat it"


def test_the_checks_notice_what_they_are_for():
    """The helpers above on small made-up cases, so a check that stopped checking is noticed too."""
    assert is_path("tools/build_pages.py") and is_path("js/") and is_path("README.md") and is_path("tests/test_*.py")
    for not_a_path in ("/h3pb/config", "h3pb:init", "ref_image_{n-1}", "builder_state", "main", "1.59.15", "--check",
                       "comfyui-frontend-package==1.59.15", "h3_prompt_builder_characters.json", "<Subject N>"):
        assert not is_path(not_a_path), not_a_path
    assert defines("def build(self):", "build") and defines("class Card extends HTMLElement {", "Card")
    assert defines("const A=1,WORDING=4,B=2", "WORDING") and defines('{"looks": {}}', "looks")
    assert defines("const catOf=id=>{", "catOf") and defines("function compose(frames=1){", "compose")
    assert not defines("x = build(1)", "build") and not defines("if WORDING == 4:", "WORDING")
    assert not defines("self.rebuild = 1", "build") and not defines("recompose()", "compose")
    assert slug("What isn't confirmed") == "what-isnt-confirmed"
    assert slug("Using it with ComfyUI's H3 nodes") == "using-it-with-comfyuis-h3-nodes"
    assert slug("Making many prompts: random and step-through") == "making-many-prompts-random-and-step-through"
    assert slug("In an app (App Mode)") == "in-an-app-app-mode"


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")

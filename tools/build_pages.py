"""Write docs/index.html (stand-alone page, GitHub Pages) and js/builder.html (opened by the ComfyUI node)
from web_src/builder.html, with prompt_options.json inlined as the starting config.
Run after changing the template or the sample options:  python tools/build_pages.py"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def render():
    with open(os.path.join(ROOT, "web_src", "builder.html"), encoding="utf-8") as f:
        tpl = f.read()
    with open(os.path.join(ROOT, "prompt_options.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    blob = json.dumps(cfg, indent=2, ensure_ascii=False).replace("</", "<\\/")  # can't close the <script>
    assert tpl.count("__CFG__") == 1, "template must contain __CFG__ exactly once"
    return tpl.replace("__CFG__", blob)


def main():
    html = render()
    for rel in ("docs/index.html", "js/builder.html"):
        path = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print("wrote", rel)


if __name__ == "__main__":
    main()

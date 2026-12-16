__version__ = "0.9.0"  # semantic versioning: keep equal to pyproject.toml and the top entry of CHANGELOG.md

from . import h3_core
from .h3_core import H3PromptBuilder
from .h3_ui import H3PromptBuilderUI

NODE_CLASS_MAPPINGS = {"H3PromptBuilder": H3PromptBuilder, "H3PromptBuilderUI": H3PromptBuilderUI}
NODE_DISPLAY_NAME_MAPPINGS = {"H3PromptBuilder": "MiniMax H3 Prompt Builder (classic dropdowns)",
                              "H3PromptBuilderUI": "MiniMax H3 Prompt Builder"}
WEB_DIRECTORY = "./js"  # js/h3_builder.js (auto-loaded by ComfyUI) and js/builder.html (the editor)

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY", "__version__"]


def _warn_options():
    """A hand-edited options file that would stop a run is reported once, in the console, when ComfyUI loads the nodes."""
    try:
        from .h3_config import semantic_problems
        problems = h3_core.packs_mod.problems() + semantic_problems(h3_core.cfg(), "prompt_options.json")
    except Exception as e:  # the check must never keep the nodes from loading
        problems = [f"prompt_options.json: could not be checked: {e}"]
    for p in problems:
        print(f"[H3 Prompt Builder] {p}")
    return problems


_warn_options()


def config_payload():
    """prompt_options.json as the editor needs it (weights included)."""
    return h3_core.cfg()


try:  # only inside ComfyUI: let the editor read the server's options
    from aiohttp import web
    from server import PromptServer

    @PromptServer.instance.routes.get("/h3pb/config")
    async def _h3pb_config(request):
        return web.json_response(config_payload())

    @PromptServer.instance.routes.get("/h3pb/packs")
    async def _h3pb_packs(request):
        """The small index of the extra option packs (the library): their categories and counts."""
        return web.json_response(h3_core.packs_mod.index())

    @PromptServer.instance.routes.get("/h3pb/pack/{pack}/{category}")
    async def _h3pb_pack(request):
        """One category of an extra pack, with its prebuilt search keys; fetched by the editor when it needs it."""
        d = h3_core.packs_mod.category_payload(request.match_info["pack"], request.match_info["category"])
        return web.json_response(d) if d else web.json_response({"error": "no such pack or category"}, status=404)
except (ImportError, AttributeError):
    pass

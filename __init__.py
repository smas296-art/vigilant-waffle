from . import h3_core
from .h3_core import H3PromptBuilder
from .h3_ui import H3PromptBuilderUI

NODE_CLASS_MAPPINGS = {"H3PromptBuilder": H3PromptBuilder, "H3PromptBuilderUI": H3PromptBuilderUI}
NODE_DISPLAY_NAME_MAPPINGS = {"H3PromptBuilder": "MiniMax H3 Prompt Builder (classic dropdowns)",
                              "H3PromptBuilderUI": "MiniMax H3 Prompt Builder"}
WEB_DIRECTORY = "./js"  # js/h3_builder.js (auto-loaded by ComfyUI) and js/builder.html (the editor)

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]


def config_payload():
    """prompt_options.json as the editor needs it (weights included)."""
    return h3_core.cfg()


try:  # only inside ComfyUI: let the editor read the server's options
    from aiohttp import web
    from server import PromptServer

    @PromptServer.instance.routes.get("/h3pb/config")
    async def _h3pb_config(request):
        return web.json_response(config_payload())
except (ImportError, AttributeError):
    pass

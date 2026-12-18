"""visual-word-magic for ComfyUI: MiniMax H3 prompts from a few linked picks."""
__version__ = "2.0.0"  # keep equal to pyproject.toml and the top entry of CHANGELOG.md

try:  # as ComfyUI loads it: a package
    from .vwm.node import VWMPrompt, VWMReference, VWMSubject, preview, subject_preview
except ImportError:  # imported on its own (pytest collects the root folder)
    from vwm.node import VWMPrompt, VWMReference, VWMSubject, preview, subject_preview

NODE_CLASS_MAPPINGS = {"VWMPrompt": VWMPrompt, "VWMSubject": VWMSubject, "VWMReference": VWMReference}
NODE_DISPLAY_NAME_MAPPINGS = {"VWMPrompt": "H3 Prompt (visual-word-magic)", "VWMSubject": "H3 Subject (visual-word-magic)",
                              "VWMReference": "H3 Reference (visual-word-magic)"}
WEB_DIRECTORY = "./web"  # picks.js (loaded by ComfyUI) and graph.json (the option web it ranks with)

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY", "__version__"]


try:  # only inside ComfyUI: the live preview on the node asks here as you edit
    from aiohttp import web
    from server import PromptServer

    @PromptServer.instance.routes.post("/vwm/preview")
    async def _vwm_preview(request):
        try:
            return web.json_response(preview(await request.json()))
        except Exception as e:  # a half-typed value must not break the canvas; the node shows the error instead
            return web.json_response({"error": f"{type(e).__name__}: {e}"}, status=400)

    @PromptServer.instance.routes.post("/vwm/subject")
    async def _vwm_subject(request):
        try:
            return web.json_response(subject_preview(await request.json()))
        except Exception as e:
            return web.json_response({"error": f"{type(e).__name__}: {e}"}, status=400)
except (ImportError, AttributeError):
    pass

"""visual-word-magic for ComfyUI: MiniMax H3 prompts from a few linked picks."""
__version__ = "2.0.0"  # keep equal to pyproject.toml and the top entry of CHANGELOG.md

try:  # as ComfyUI loads it: a package
    from .vwm.node import VWMPrompt, VWMReference, VWMSubject
except ImportError:  # imported on its own (pytest collects the root folder)
    from vwm.node import VWMPrompt, VWMReference, VWMSubject

NODE_CLASS_MAPPINGS = {"VWMPrompt": VWMPrompt, "VWMSubject": VWMSubject, "VWMReference": VWMReference}
NODE_DISPLAY_NAME_MAPPINGS = {"VWMPrompt": "H3 Prompt (visual-word-magic)", "VWMSubject": "H3 Subject (visual-word-magic)",
                              "VWMReference": "H3 Reference (visual-word-magic)"}
WEB_DIRECTORY = "./web"  # picks.js (loaded by ComfyUI) and graph.json (the option web it ranks with)

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY", "__version__"]

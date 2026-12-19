"""The expanded lists remain linked, without changing the opening showcase."""
from vwm import graph as G
from vwm.node import prompt_result


ORIGINAL = {"place": 18, "weather": 7, "light": 10, "mood": 9, "style": 7,
            "lens": 4, "subject": 19, "action": 9, "ambience": 8, "music": 6}


def test_expanded_choices_link_to_existing_traits():
    graph = G.load()
    traits = {tag for field, options in graph.lists.items()
              for option in options[:ORIGINAL.get(field)] for tag in option.tags}
    added = 0
    for field, start in ORIGINAL.items():
        new = graph.lists[field][start:]
        assert len(new) >= 10, field
        added += len(new)
        assert len({text.casefold() for text in graph.texts(field)}) == start + len(new)
        for option in new:
            assert option.tags and option.likes and option.w > 0, option.t
            assert option.tags | option.likes | option.clash <= traits, option.t
            assert not option.clash & (option.tags | option.likes), option.t
    assert added >= 120


def test_seed_zero_showcase_scene():
    assert prompt_result({"seed": 0, "reel": "showcase"})["values"] == {
        "framing": "", "move": "", "subject": "main subject", "action": "",
        "place": "in an empty desert", "time": "at dusk", "weather": "under clear skies",
        "light": "with warm golden-hour light", "mood": "with sparks in the air",
        "style": "anime", "lens": "on a wide lens", "ambience": "crashing waves",
        "music": "sparse percussion",
    }

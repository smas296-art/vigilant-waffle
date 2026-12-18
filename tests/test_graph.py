"""The option web: picks add traits; clashes hide options; fills are seeded, coherent and explained."""
import json

from vwm import graph as G

TOY = {"order": ["time", "light", "music"], "labels": {},
       "lists": {"time": [{"t": "at night", "tags": "night dark", "clash": "day"}, {"t": "at midday", "tags": "day bright", "clash": "night"}],
                 "light": [{"t": "lit by neon signs", "tags": "neon night", "likes": "night", "clash": "day"},
                           {"t": "with harsh sun", "tags": "day bright", "clash": "night"},
                           {"t": "with soft light", "tags": "soft"}],
                 "music": [{"t": "low synth pads", "likes": "neon night"}, {"t": "bright ukulele", "likes": "day", "clash": "dark"}]}}


def toy():
    return G.Graph(TOY)


def test_clash_hides_both_ways():
    g, s = toy(), G.Scene()
    s.add(g.option("time", "at night"), "time")
    fitting, hidden = G.rank(g, "light", s)
    assert [o.t for o, *_ in fitting] == ["lit by neon signs", "with soft light"]
    assert hidden[0][0].t == "with harsh sun" and "night (time)" in hidden[0][1]
    s2 = G.Scene()
    s2.add(g.option("light", "lit by neon signs"), "light")  # neon cannot stand day: options tagged day go
    fitting, hidden = G.rank(g, "time", s2)
    assert [o.t for o, *_ in fitting] == ["at night"] and hidden[0][0].t == "at midday"
    s3 = G.Scene()
    s3.add(G.Option({"t": "x", "clash": "day"}), "light")
    assert G.rank(g, "time", s3)[1][0][1] == "light rules out day"


def test_fill_follows_locked_pick_and_explains():
    g = toy()
    for seed in range(20):
        r = G.resolve(g, {"time": (G.LOCKED, "at night")}, seed=seed)
        assert r.values["light"] != "with harsh sun" and r.values["music"] == "low synth pads"
        assert r.why["time"] == "locked" and "night (time" in r.why["music"]


def test_same_seed_same_result_and_seeds_vary():
    g = G.load()
    a = [G.resolve(g, {}, seed=s).values for s in range(6)]
    assert a == [G.resolve(g, {}, seed=s).values for s in range(6)]
    assert len({json.dumps(x, sort_keys=True) for x in a}) > 3


def test_off_and_fill_dial():
    g = toy()
    r = G.resolve(g, {"light": (G.OFF, "")}, seed=1)
    assert r.values["light"] == "" and r.why["light"] == "off"
    r = G.resolve(g, {"time": (G.LOCKED, "at night")}, fill="none")
    assert r.values == {"time": "at night", "light": "", "music": ""}
    r = G.resolve(g, {"time": (G.LOCKED, "at night")}, fill="light", seed=3)
    assert r.values["light"] == "lit by neon signs" and r.values["music"] == "low synth pads"  # only linked ones


def test_locked_clash_wins_and_is_noted():
    r = G.resolve(toy(), {"time": (G.LOCKED, "at night"), "light": (G.LOCKED, "with harsh sun")})
    assert r.values["light"] == "with harsh sun" and any("clashes" in x for x in r.rules)


def test_own_words_join_the_web():
    g = toy()
    r = G.resolve(g, {"time": (G.LOCKED, "under a full moon")}, seed=0)  # moon -> night dark (lexicon)
    assert r.values["light"] != "with harsh sun" and r.values["music"] == "low synth pads"
    r = G.resolve(g, {}, seed=0, extra=[("S1", "a man in a neon-lit bar")])
    assert r.values["time"] == "at night" and "S1: your words add" in r.rules[0]


def test_weights_and_ban():
    g = toy()
    assert all(G.resolve(g, {}, seed=s, ban="night, neon").values["time"] == "at midday" for s in range(10))
    assert all(G.resolve(g, {}, seed=s, weights="midday=0").values["time"] == "at night" for s in range(10))


def test_real_web_is_coherent():
    """No seed may put a night-only light in a midday scene, or rain sounds in a desert."""
    g = G.load()
    for s in range(60):
        v = G.resolve(g, {"time": (G.LOCKED, "at midday")}, seed=s).values
        assert v["light"] not in ("lit by neon signs", "with cold moonlight", "with flickering streetlights"), (s, v)
        v = G.resolve(g, {"place": (G.LOCKED, "in an empty desert")}, seed=s).values
        assert v["ambience"] not in ("steady rain", "footsteps on wet pavement") and "rain" not in v["weather"], (s, v)


def test_graph_file_is_sound():
    g = G.load()
    assert set(g.order) == set(g.lists)
    for f, opts in g.lists.items():
        texts = [o.t for o in opts]
        assert len(texts) == len(set(texts)) and all(t.strip() == t and t for t in texts), f

"""Exercise the shot helper with the real frontend, picker and graph."""
from .test_panel_real import open_app, page, real_comfy, shown, widget  # noqa: F401


def mount(page, kind="person"):
    page.evaluate("""async ([pack, kind]) => {
        const root = `/extensions/${pack}/`;
        const {beatTools} = await import(root + 'beatTools.js');
        const graph = await (await fetch(root + 'graph.json')).json();
        document.querySelector('#beat-test')?.remove();
        const host = document.createElement('div');
        host.id = 'beat-test';
        host.style.cssText = 'position:fixed;top:100px;left:40px;width:420px;z-index:99999';
        document.body.append(host);
        window.edits = 0;
        window.cards = [{lines: []}, {lines: ['S1 waits'], cut: {at: 3}}, {lines: ['# note', '  ']}];
        const res = {kind, planned: true, subjects: [{n:1, noun:'lead'}, {n:2, noun:'red fox'}],
                     ranks:{action:{fit:[['reads quietly', 2, 'quiet']]}}};
        const render = () => host.replaceChildren(beatTools({shots: cards, index: 1, res, graph,
            commit: () => { window.edits++; render(); }}));
        render();
    }""", [real_comfy.PACK, kind])
    return page.locator("#beat-test")


def choose(page, row, label, query):
    row.get_by_role("button", name=label, exact=True).click(timeout=2000)
    page.locator(".vwm-pop input").fill(query, timeout=2000)
    page.keyboard.press("Enter")


def test_search_ranked_action_in_planned_shot(page):
    row = mount(page)
    choose(page, row, "Action", "reads")
    assert page.evaluate("cards[1]") == {"lines": ["S1 waits", "S1 reads quietly"], "cut": {"at": 3}}
    assert page.evaluate("edits") == 1


def test_switch_linked_subject(page):
    row = mount(page)
    choose(page, row, "S1", "fox")
    assert page.evaluate("edits") == 0
    choose(page, row, "Action", "scent")
    assert page.evaluate("cards[1].lines.at(-1)").startswith("S2 catches a scent")


def test_fill_empty_only_once_for_each_kind(page):
    for kind, verb in [("person", "steps"), ("animal", "catches"), ("vehicle", "glides"),
                       ("object", "catches"), ("place", "emerges")]:
        row = mount(page, kind)
        fill = row.get_by_role("button", name="Fill empty")
        fill.click(timeout=2000)
        first, middle, last = page.evaluate("cards")
        assert first["lines"][0].startswith("S1 " + verb)
        assert middle == {"lines": ["S1 waits"], "cut": {"at": 3}}
        assert last["lines"][0] == "# note"
        assert last["lines"][-1].startswith("S1 ") and last["lines"][-1] != first["lines"][0]
        assert fill.is_disabled() and page.evaluate("edits") == 1


def test_add_sound_and_scene_to_real_plan(page):
    page.evaluate("document.querySelector('#beat-test')?.remove()")
    open_app(page)
    row = page.locator(".vwma .vwma-beat-tools")
    assert row.evaluate("r => getComputedStyle(r).flexWrap === 'wrap' && r.scrollWidth <= r.clientWidth")
    original = page.locator(".vwma-beats").input_value()
    choose(page, row, "Sound", "echo")
    shown(page, "echo")
    choose(page, row, "Scene", "shadow")
    shown(page, "shadow")
    beats = widget(page, "beats")
    assert original and original in beats and "sound: " in beats and "shadow" in beats
    assert "cut" in beats


def test_layer_sequence_without_overwriting(page):
    page.evaluate("document.querySelector('#beat-test')?.remove()")
    open_app(page)
    original = widget(page, "beats")
    row = page.locator(".vwma .vwma-beat-tools")
    choose(page, row, "Sequence", "storm")
    edited = widget(page, "beats")
    page.wait_for_function("() => /thunder/i.test(document.querySelector('.vwma-out').textContent)", timeout=4000)
    assert "rain" in edited and "thunder" in edited
    assert all(line in edited for line in original.splitlines())
    page.click(".vwl-undo")
    assert widget(page, "beats") == original

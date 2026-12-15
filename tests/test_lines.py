"""Conversations under wording 2: several spoken lines per shot, each with its own speaker(s), verb, language and
on-screen/off-screen switch; (S) numbers follow who speaks first.  Runs without ComfyUI:  python tests/test_lines.py"""
import importlib
import json

from _load import load_core, load_package, PKG

core = load_core()
load_package()
ui = importlib.import_module(PKG + ".h3_ui")
Node = ui.H3PromptBuilderUI
IDS = core.flat(core.cfg()["subjects"]["identity"])
WOMAN, MAN, CHILD = (next(o for o in IDS if o.endswith(core.SEP + x)) for x in ("woman", "man", "child"))


def st(mode="i2va", shots=1, wording=2, **vals):
    """Subject 1 a woman, subject 2 a man with the voice "deep, steady" (the plan's worked examples)."""
    base = {"subj1_identity": WOMAN, "subj2_identity": MAN, "subj2_voice": "deep, steady", "s2_cut": "2.0", "s3_cut": "4.0"}
    base.update(vals)
    s = {"v": 1, "ui": {"mode": mode, "len": 243, "lenMode": "preset", "shots": shots}, "vals": base, "vary": []}
    if wording:
        s["wording"] = wording
    return s


def run(s, level=0):
    return Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[level])


def line(i, k, who, text, **more):
    d = {f"s{i}_l{k}_who": who, f"s{i}_l{k}_text": text}
    d.update({f"s{i}_l{k}_{a}": b for a, b in more.items()})
    return d


def lines(*ls):
    out = {}
    for d in ls:
        out.update(d)
    return out


def spoken(prompt):
    """The description's dialogue part: from the first sentence that carries an (S..) on."""
    desc = next(x for x in prompt.split("\n") if x.startswith(("integrated_multimodal_description: ", "detailed_description: ")))
    return desc


def test_worked_examples():
    out = run(st(**lines(line(1, 1, "2", "Thank you."), line(1, 2, "1", "You're welcome.", verb="replies"))))
    assert ("The man with a deep, steady voice (S1) says: <d>[English] Thank you.</d> "
            "The woman (S2) replies: <d>[English] You're welcome.</d>") in out[0], out[0]
    out = run(st(**line(1, 1, "1", "I still remember that road.", off=True)))
    assert ("The woman (S1) says in an off-screen voiceover: <d>[English] I still remember that road.</d> "
            "while the woman's lips remain completely closed.") in out[0], out[0]
    out = run(st(**line(1, 1, "1,2", "Wait for us!", verb="shouts")))
    assert "The woman and the man (S1,S2) shout together, <d>[English] Wait for us!</d>" in out[0], out[0]


def test_numbers_follow_first_speaker():
    # slot 2 speaks first, so the man is S1 everywhere and the woman S2, across shots
    out = run(st(shots=2, **lines(line(1, 1, "2", "One."), line(1, 2, "1", "Two."), line(2, 1, "2", "Three."),
                                  line(2, 2, "1", "Four."))))
    d = spoken(out[0])
    for want in ("man with a deep, steady voice (S1) says: <d>[English] One.</d>", "The woman (S2) says: <d>[English] Two.</d>",
                 "The man (S1) says: <d>[English] Three.</d>", "The woman (S2) says: <d>[English] Four.</d>"):
        assert want in d, (want, d)
    # in a joint line new speakers are numbered in slot order; a speaker who already has a number keeps it
    three = dict(subj3_identity=CHILD)
    out = run(st(**three, **lines(line(1, 1, "3", "Me first."), line(1, 2, "1,2,3", "All of us."))))
    assert "The child (S1) says: <d>[English] Me first.</d>" in out[0], out[0]
    assert "The child, the woman and the man (S1,S2,S3) say together, <d>[English] All of us.</d>" in out[0], out[0]
    # a line that is not written takes no number: no text, no speaker, a speaker with no identity, or a shot not in use
    out = run(st(shots=1, **lines(line(1, 1, "2", "   "), line(1, 2, "", "Nobody."), line(1, 3, "3", "No identity."),
                                  line(1, 4, "1", "Here."), line(2, 1, "2", "Unused shot."))))
    assert "The woman (S1) says: <d>[English] Here.</d>" in out[0], out[0]
    assert out[0].count("<d>") == 1 and "(S2)" not in out[0] and "Unused shot" not in out[0], out[0]
    # the helper is the one numbering: {slot: n}
    kw = lines(line(1, 1, "2", "One."), line(1, 2, "1,3", "Two."), line(2, 1, "3", "Unused."))
    assert core.speaker_numbers(kw, 1, [1, 2, 3]) == {2: 1, 1: 2, 3: 3}
    assert core.speaker_numbers(kw, 1, [1, 2]) == {2: 1, 1: 2}
    assert core.speaker_numbers({}, 3, [1, 2, 3]) == {}


def test_no_slot_number_is_printed():
    # wording 1 printed the slot ("(S2)" for subject 2); wording 2 never does
    out = run(st(**three_lines()))
    assert "(S1)" in out[0] and "(S2)" not in out[0] and "(S3)" not in out[0], out[0]


def three_lines():
    return lines(line(1, 1, "2", "One."), line(1, 2, "2", "Two.", verb="asks"), line(1, 3, "2", "Three.", verb="whispers"))


def test_voice_on_first_line_only():
    out = run(st(shots=2, **lines(line(1, 1, "2", "One."), line(1, 2, "2", "Two."), line(2, 1, "2", "Three."))))
    assert out[0].count("with a deep, steady voice") == 1, out[0]
    assert "The man with a deep, steady voice (S1) says: <d>[English] One.</d> The man (S1) says: <d>[English] Two.</d>" in out[0]
    # Full reference puts it after the verb
    out = run(st("ref2va", **lines(line(1, 1, "2", "One.", verb="asks"), line(1, 2, "2", "Two."))))
    assert "<Subject 2> (S1) asks in a deep, steady voice, <d>[English] One.</d> <Subject 2> (S1) says, <d>[English] Two.</d>" in out[0], out[0]
    # a joint line carries no voice and does not use it up; the speaker's first line alone has it
    out = run(st(**lines(line(1, 1, "1,2", "Both."), line(1, 2, "2", "Alone."))))
    assert "The woman and the man (S1,S2) say together, <d>[English] Both.</d>" in out[0], out[0]
    assert "The man with a deep, steady voice (S2) says: <d>[English] Alone.</d>" in out[0], out[0]
    # voiceover in a base mode keeps the voice phrase
    out = run(st(**line(1, 1, "2", "One.", off=True)))
    assert "The man with a deep, steady voice (S1) says in an off-screen voiceover: <d>[English] One.</d>" in out[0], out[0]


def test_voiceover_sentence_and_lips():
    # the speaker is in the shot: the guide's sentence about closed lips follows; the verb is ignored
    out = run(st(**line(1, 1, "1", "I still remember that road.", off=True, verb="shouts")))
    assert ("The woman (S1) says in an off-screen voiceover: <d>[English] I still remember that road.</d> "
            "while the woman's lips remain completely closed.") in out[0], out[0]
    assert "shout" not in out[0]
    # not in the shot: no lips sentence, and no "isn't in this shot" note (for a voiceover that is not a problem)
    out = run(st(s1_subj1_here=False, **line(1, 1, "1", "I still remember that road.", off=True)))
    assert "The woman (S1) says in an off-screen voiceover: <d>[English] I still remember that road.</d>" in out[0], out[0]
    assert "lips" not in out[0] and "isn't in this shot" not in out[6], out
    # the same line on screen with the speaker absent keeps the note, with no S number that could be read as a slot
    out = run(st(s1_subj1_here=False, **line(1, 1, "1", "Hello.")))
    assert "- Shot 1, line 1: Subject 1 speaks but isn't in this shot. Tick them in, or make the line an off-screen voiceover." \
        in out[6].split("\n"), out[6]
    run(st(s1_subj1_here=False, **line(1, 1, "1", "Hello.")), level=1)  # a note, not a blocking problem
    # Full reference
    out = run(st("ref2va", **line(1, 1, "1", "Far away.", off=True)))
    assert "<Subject 1> (S1) says in an off-screen voiceover, <d>[English] Far away.</d> while <Subject 1>'s lips remain completely closed." \
        in out[0], out[0]
    out = run(st("ref2va", s1_subj1_here=False, **line(1, 1, "1", "Far away.", off=True)))
    assert "<Subject 1> (S1) says in an off-screen voiceover, <d>[English] Far away.</d>" in out[0] and "lips" not in out[0], out[0]
    # together and off screen; the "while" part only when all of them are in the shot
    out = run(st(**line(1, 1, "1,2", "We were young.", off=True, verb="sings")))
    assert ("The woman and the man (S1,S2) say together in an off-screen voiceover, <d>[English] We were young.</d> "
            "while their lips remain completely closed.") in out[0], out[0]
    out = run(st(s1_subj2_here=False, **line(1, 1, "1,2", "We were young.", off=True)))
    assert "(S1,S2) say together in an off-screen voiceover, <d>[English] We were young.</d>" in out[0] and "lips" not in out[0], out[0]


def test_together_wording():
    three = dict(subj3_identity=CHILD)
    out = run(st(**line(1, 1, "1,2", "Wait for us!", verb="shouts")))
    assert "The woman and the man (S1,S2) shout together, <d>[English] Wait for us!</d>" in out[0], out[0]
    out = run(st(**three, **line(1, 1, "1,2,3", "Wait for us!")))
    assert "The woman, the man and the child (S1,S2,S3) say together, <d>[English] Wait for us!</d>" in out[0], out[0]
    out = run(st("ref2va", **line(1, 1, "1,2", "Wait for us!", verb="shouts")))
    assert "<Subject 1> and <Subject 2> (S1,S2) shout together, <d>[English] Wait for us!</d>" in out[0], out[0]
    out = run(st("ref2va", **three, **line(1, 1, "1,2,3", "Wait for us!")))
    assert "<Subject 1>, <Subject 2> and <Subject 3> (S1,S2,S3) say together, <d>[English] Wait for us!</d>" in out[0], out[0]
    # ids ascend by speaker number, and the names follow them
    out = run(st(**three, **lines(line(1, 1, "3", "Hi."), line(1, 2, "2", "Hi."), line(1, 3, "1,2,3", "Go!", verb="calls out"))))
    assert "The child, the man and the woman (S1,S2,S3) call out together, <d>[English] Go!</d>" in out[0], out[0]
    # a joint line where one of them has no identity is written for the others, and says so
    out = run(st(**line(1, 1, "1,3", "Wait.")))
    assert "The woman (S1) says: <d>[English] Wait.</d>" in out[0], out[0]
    assert "- Shot 1, line 1: Subject 3 has no identity, so the line is written without them." in out[6].split("\n"), out[6]


def test_verbs_singular_and_plural():
    assert list(core.VERBS) == ["says", "asks", "replies", "whispers", "shouts", "murmurs", "calls out", "sings"]
    assert core.MAX_LINES == 4
    for verb, plural in core.VERBS.items():
        out = run(st(**line(1, 1, "1", "Hello.", verb=verb)))
        assert f"The woman (S1) {verb}: <d>[English] Hello.</d>" in out[0], (verb, out[0])
        out = run(st(**line(1, 1, "1,2", "Hello.", verb=verb)))
        assert f"The woman and the man (S1,S2) {plural} together, <d>[English] Hello.</d>" in out[0], (verb, out[0])
        out = run(st("ref2va", **line(1, 1, "1", "Hello.", verb=verb)))
        assert f"<Subject 1> (S1) {verb}, <d>[English] Hello.</d>" in out[0], (verb, out[0])
    # a verb the editor does not write falls back to "says"; a missing one too
    for verb in ("yodels", "", None, 5, ["says"]):
        out = run(st(**line(1, 1, "1", "Hello.", verb=verb)))
        assert "The woman (S1) says: <d>[English] Hello.</d>" in out[0], (verb, out[0])


def test_per_line_language():
    out = run(st(**lines(line(1, 1, "1", "Hello.", lang="English"), line(1, 2, "2", "Konnichiwa.", lang="Japanese"),
                         line(1, 3, "1", "Bonjour.", lang="$'"), line(1, 4, "2", "Hm.", lang=""))))
    for want in ("<d>[English] Hello.</d>", "<d>[Japanese] Konnichiwa.</d>", "<d>[$'] Bonjour.</d>", "<d>[English] Hm.</d>"):
        assert want in out[0], (want, out[0])
    for lang in (None, 5, ["x"]):  # not text: English, never an exception
        assert "<d>[English] Hello.</d>" in run(st(**line(1, 1, "1", "Hello.", lang=lang)))[0], lang


def test_lines_follow_extra_text_in_order():
    out = run(st("l2va", s1_extra="Rain falls.", **lines(line(1, 1, "1", "One."), line(1, 3, "2", "Three."), line(1, 4, "1", "Four."))))
    d = spoken(out[0])
    a, b, c, e, f = (d.index(x) for x in ("Rain falls.", "One.</d>", "Three.</d>", "Four.</d>", "The final frame matches"))
    assert a < b < c < e < f, d


def test_line_cleaning_is_todays_with_line_numbers():
    out = run(st(**lines(line(1, 1, "1", '"Wait for me"'), line(1, 2, "2", "Hmm..."), line(1, 3, "1", "Yes \U0001F600!"))))
    assert "<d>[English] Wait for me.</d>" in out[0], out[0]
    notes = out[6].split("\n")
    for want in ("- Shot 1, line 1: removed the quotation marks around the spoken line (the <d> tag marks it).",
                 "- Shot 1, line 1: added a full stop to the end of the spoken line.",
                 "- Shot 1, line 2: the spoken line has an ellipsis, which can make speech harder to understand. End with . ? or !",
                 "- Shot 1, line 3: the spoken line has an emoji, which can make speech harder to understand."):
        assert want in notes, (want, notes)
    # only quotation marks: nothing is left to say, and it takes no number
    out = run(st(**lines(line(1, 1, "2", '""'), line(1, 2, "1", "Here."))))
    assert out[0].count("<d>") == 1 and "The woman (S1) says" in out[0], out[0]


def test_line_without_speaker_or_identity_is_left_out():
    for who, note in (("", "Shot 1, line 2 has no speaker, so it is left out."),
                      (None, "Shot 1, line 2 has no speaker, so it is left out."),
                      ("banana", "Shot 1, line 2 has no speaker, so it is left out."),
                      ("3", "Shot 1, line 2: its speaker has no identity, so it is left out."),
                      ("9", "Shot 1, line 2: its speaker has no identity, so it is left out.")):
        s = st(**lines(line(1, 1, "1", "Kept."), line(1, 2, who, "Dropped.")))
        out = run(s)
        assert "Dropped" not in out[0] and out[0].count("<d>") == 1, (who, out[0])
        assert "- " + note in out[6].split("\n"), (who, out[6])
        assert out[6].count("left out") == 1, (who, out[6])
        try:  # blocking
            run(s, level=1)
        except ValueError as e:
            assert note in str(e), (who, str(e))
        else:
            raise AssertionError(f"strict should stop on who={who!r}")
        off = run(s, level=2)  # checks off: still left out, never a bare "(S..) says:"
        assert "Dropped" not in off[0] and off[6] == "(checks off)", (who, off)
    # nothing to say, nothing to warn about; and a shot that is not in use is not checked
    assert "left out" not in run(st(**lines(line(1, 1, "", "  "), line(2, 1, "", "Unused."))))[6]
    # wording 2 never prints a bare speaker
    for who in ("", "3", "9", "banana"):
        assert ") says" not in run(st(**line(1, 1, who, "Hello.")))[0]


def test_who_parser_survives_rubbish():
    P = core.parse_who
    assert P("1", [1, 2]) == [1] and P("1,2", [1, 2]) == [1, 2] and P("1,2,3", [1, 2, 3]) == [1, 2, 3]
    assert P("2,1", [1, 2]) == [1, 2]  # ascending
    assert P("1,1", [1, 2]) == [1]  # no repeats
    assert P("1,3", [1, 2]) == [1]  # only slots with an identity
    assert P("1,2", (j for j in (1, 2))) == [1, 2]  # any iterable of slots
    for bad in ("9", "a,b", "", " 1", "1, 2", "1,", ",1", "S1", "0", "10", "1.0", "1\n", None, 1, 1.0, True, ["1"], {"1": 1}):
        assert P(bad, [1, 2, 3]) == [], bad
    for who in ("9", "a,b", "1,1", None, 7, ["1"], {"a": 1}, True):
        for level in (0, 2):
            out = run(st(**line(1, 1, who, "Hello.")), level)  # never an exception
            assert ("<d>" in out[0]) == (who == "1,1"), (who, out[0])
    # text that is not text is no line
    for text in (None, 5, ["Hello."], True):
        out = run(st(**line(1, 1, "1", text)))
        assert "<d>" not in out[0] and "left out" not in out[6], (text, out)


def test_too_many_words_for_the_shot():
    """A shot whose lines hold more words than fit at about 2.5 words a second gets a note that does not stop the node;
    the text is written as it is. All lines of the shot count together, voiceovers too, and only the words of the lines
    themselves (split at white space; the language tag is not counted)."""
    def at(n_shots, length, **ls):
        s = st(shots=n_shots, **ls)
        s["ui"]["len"] = length
        del s["vals"]["s2_cut"], s["vals"]["s3_cut"]  # even cuts
        return run(s)
    words = lambda n: " ".join(["word"] * n) + "."
    fit = ("Shot 1 has 13 spoken words in 5.2 s; about 12 fit at 2.5 words a second. "
           "Shorten the lines, give one to another shot or make the shot longer.")
    out = at(1, 124, **line(1, 1, "1", words(13)))  # 124 frames: 5.2 s, 12 words fit
    assert ("- " + fit) in out[6], out[6]
    assert "<d>[English] " + words(13) + "</d>" in out[0], out[0]
    assert "spoken words" not in at(1, 124, **line(1, 1, "1", words(12)))[6]
    assert "spoken words" not in at(1, 124, **line(1, 1, "1", words(12), lang="Japanese"))[6]  # the tag is not a word
    out = at(1, 124, **lines(line(1, 1, "1", words(7)), line(1, 2, "2", words(5)), line(1, 3, "1,2", "Yes, sir.", off=True)))
    assert "- Shot 1 has 14 spoken words in 5.2 s; about 12 fit" in out[6], out[6]  # 7 + 5 + 2, a voiceover too
    out = at(1, 124, **lines(line(1, 1, "1", "  word \u3000 word\u2028word  ")))  # any white space splits, none counts
    assert "spoken words" not in out[6], out[6]
    # each shot is judged by its own length: 243 frames in two even shots are 5.1 s and 5.0 s
    out = at(2, 243, **lines(line(1, 1, "1", words(12)), line(2, 1, "2", words(13))))
    assert "spoken words" in out[6] and "Shot 1 has" not in out[6], out[6]
    assert "- Shot 2 has 13 spoken words in 5.0 s; about 12 fit at 2.5 words a second." in out[6], out[6]
    # a note, never a stop
    s = st(**line(1, 1, "1", words(40)))
    Node().run(json.dumps(s), 3, core.PICK_MODES[0], core.CHECKS[1])
    # wording 1 has no such note
    s = st(wording=0, s1_speaker="S1", s1_dialogue_line=words(40))
    assert "spoken words" not in run(s)[6], run(s)[6]

def test_old_fields_upgrade():
    old = st(s1_spk="S1,S2", s1_line="Wait for us", s1_lang="Japanese", s2_spk="S2", s2_line="Okay.", shots=2)
    new = st(shots=2, **lines(line(1, 1, "1,2", "Wait for us", lang="Japanese", verb="says", off=False),
                              line(2, 1, "2", "Okay.", lang="English", verb="says", off=False)))
    out = run(old)
    assert out == run(new)
    assert "The woman and the man (S1,S2) say together, <d>[Japanese] Wait for us.</d>" in out[0], out[0]
    assert "The man (S1,S2)" not in out[0] and "The man with a deep, steady voice (S2) says: <d>[English] Okay.</d>" in out[0], out[0]
    # the table: "S1" -> "1", "S1,S2" -> "1,2", anything else -> ""
    up = ui.upgrade_vals
    for spk, who in (("S1", "1"), ("S2", "2"), ("S3", "3"), ("S1,S2", "1,2"), ("(none)", ""), ("", ""), ("S9", ""), ("banana", ""),
                     ("S1,S1", ""), ("1", ""), (None, ""), (7, "")):
        got = up({"s1_spk": spk, "s1_line": "Hi.", "s1_lang": "French"}, {})
        assert (got["s1_l1_who"], got["s1_l1_text"], got["s1_l1_lang"]) == (who, "Hi.", "French"), (spk, got)
    # only missing new fields are filled; a new field that is there wins; the input is not changed
    vals = {"s1_spk": "S1", "s1_line": "Old.", "s1_l1_who": "2", "s1_l1_text": "New.", "s3_line": "Third."}
    got = up(vals, {})
    assert (got["s1_l1_who"], got["s1_l1_text"], got["s3_l1_text"]) == ("2", "New.", "Third.") and "s1_l1_lang" not in got
    assert "s3_l1_text" not in vals
    assert up({}, {}) == {}
    # a speaker the old field could not have is left out with the new message, in every check level
    out = run(st(s1_spk="banana", s1_line="Hello."))
    assert "<d>" not in out[0] and "- Shot 1, line 1 has no speaker, so it is left out." in out[6].split("\n"), out


def test_wording_1_dialogue_unchanged():
    # today's text: the slot number is printed, one line per shot, and the new fields are not read
    old = st(wording=None, s1_spk="S2", s1_line="Thank you", **line(1, 1, "1", "Ignored.", verb="shouts"))
    out = run(old)
    assert "The man with a deep, steady voice (S2) says: <d>[English] Thank you.</d>" in out[0], out[0]
    assert "Ignored" not in out[0] and "shout" not in out[0]
    assert "- Shot 1: added a full stop to the end of the spoken line." in out[6].split("\n"), out[6]
    assert run(dict(old, wording=1)) == out
    out = run(st(wording=None, s1_spk="S1,S2", s1_line="Wait."))
    assert "The woman and the man (S1,S2) say together: <d>[English] Wait.</d>" in out[0], out[0]


def test_one_whitespace_class():
    """The node and the editor trim a spoken line with one explicit set of characters (h3_core.WS), not with each
    language's own idea of white space: U+FEFF is white space to JavaScript only, U+0085 and U+001C..1F to Python only."""
    for blank in ("﻿", "\x85", "\x1c", "\x1d\x1e\x1f", " \t\n  　﻿\x85 "):
        out = run(st(**lines(line(1, 1, "1", blank), line(1, 2, "2", "Second."))))
        assert out[0].count("<d>") == 1 and "The man with a deep, steady voice (S1) says: <d>[English] Second.</d>" in out[0], (blank, out[0])
        assert "left out" not in out[6] and "full stop" not in out[6], (blank, out[6])
        # nothing typed is not "a line without a speaker" either
        assert "left out" not in run(st(**line(1, 1, "", blank)))[6], blank
    for text in ("﻿Hi.\x85", "\x1cHi.﻿", "\x85 Hi.\x1f "):
        out = run(st(**line(1, 1, "1", text)))
        assert "(S1) says: <d>[English] Hi.</d>" in out[0], (text, out[0])
        assert "full stop" not in out[6], (text, out[6])
    for text in ("Hi,﻿;", "Hi:\x85,", "Hi ;\x1c:"):  # the tail that makes way for the full stop
        out = run(st(**line(1, 1, "1", text)))
        assert "<d>[English] Hi.</d>" in out[0], (text, out[0])
    for text in ('"﻿Hi.\x85"', '"\x1eHi.﻿"'):  # inside the quotation marks that are taken off
        out = run(st(**line(1, 1, "1", text)))
        assert "<d>[English] Hi.</d>" in out[0] and "full stop" not in out[6], (text, out[0], out[6])
    assert core.trim("﻿\x85 a b \x1c　") == "a b" and core.trim("") == "" and core.trim("\x85") == ""
    assert core.trim("​") == "​"  # zero-width space is white space to neither language


def test_non_string_line_fields():
    """A hand-edited state can hold a number, a list or null where the editor writes text. Both sides drop such a
    line field and use its default (h3_ui.upgrade_vals and the editor's migrate), so they agree before Save too."""
    for bad in (5, 5.5, 0, True, None, ["Hi."], {"a": 1}):
        out = run(st(**lines(line(1, 1, "1", bad), line(1, 2, "2", "Second."))))
        assert out[0].count("<d>") == 1 and "(S1) says: <d>[English] Second.</d>" in out[0], (bad, out[0])
        out = run(st(**line(1, 1, "1", "Hi.", lang=bad)))
        assert "<d>[English] Hi.</d>" in out[0], (bad, out[0])
        out = run(st(**line(1, 1, "1", "Hi.", verb=bad)))
        assert "The woman (S1) says: <d>" in out[0], (bad, out[0])
        out = run(st(**line(1, 1, bad, "Hi.")))
        assert "<d>" not in out[0] and "- Shot 1, line 1 has no speaker, so it is left out." in out[6].split("\n"), (bad, out)
    # the voiceover switch is on only when it is exactly true
    for bad in (1, "yes", "false", [1], {"a": 1}, 0, None, "", False):
        out = run(st(**line(1, 1, "1", "Hi.", off=bad)))
        assert "The woman (S1) says: <d>[English] Hi.</d>" in out[0] and "voiceover" not in out[0], (bad, out[0])
    assert "says in an off-screen voiceover" in run(st(**line(1, 1, "1", "Hi.", off=True)))[0]
    # the rule itself, as the editor's migrate() has it: dropped, never converted
    up = ui.upgrade_vals({"s1_l1_text": 5, "s1_l1_who": 1, "s1_l1_lang": None, "s1_l1_verb": ["says"], "s1_l1_off": "yes",
                          "s2_l3_text": "kept", "s2_l3_off": True, "s2_l3_who": "1,2", "s1_weather": 5}, ms=3)
    assert up == {"s2_l3_text": "kept", "s2_l3_off": True, "s2_l3_who": "1,2", "s1_weather": 5}, up
    # an old field that is not text is dropped after it has moved to its new name
    up = ui.upgrade_vals({"s1_line": 5, "s1_lang": 7, "s1_spk": "S1"}, ms=3)
    assert "s1_l1_text" not in up and "s1_l1_lang" not in up and up["s1_l1_who"] == "1", up
    assert "<d>" not in run(st(s1_line=5, s1_lang=7, s1_spk="S1"))[0]


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok ", name)
    print(f"\n{n} tests passed")

"""The prompt checker: mistakes MiniMax's and ComfyUI's H3 guides warn about, in the words you typed. It only warns."""
import re

from .lexicon import ATTR_WORDS
from .write import ATTR_NAMES, leads

NEG_RE = re.compile(r"\b(no|not|don't|dont|do not|never|without|avoid|nothing|nobody|no one)\b", re.I)
QUOTED_SPEECH_RE = re.compile(r"\b(says?|said|asks?|asked|shouts?|shouted|whispers?|whispered|yells?|yelled|replies|replied)\b[^\"“”]{0,25}[\"“]", re.I)
RANGE_RE = re.compile(r"\[?\s*\d+(?:\.\d+)?\s*s?\s*(?:-|–|to)\s*\d+(?:\.\d+)?\s*s(?:ec(?:onds?)?)?\b\s*\]?", re.I)
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕]")


def free_text(where, text, notes):
    if not text:
        return
    m = NEG_RE.search(text)
    if m:
        notes.append(f'{where} says "{m.group(0)}". H3 runs without a negative prompt, so this can add the very thing you '
                     "want to exclude. Describe what should be there instead.")
    if QUOTED_SPEECH_RE.search(text):
        notes.append(f"{where} looks like dialogue in quotation marks. Spoken lines are not in this version yet; "
                     "quoted words can come out as on-screen text.")
    if RANGE_RE.search(text):
        notes.append(f"{where} has a time range. H3 wants single cut times: begin a shot with a line like 'cut 5: close-up'.")
    if EMOJI_RE.search(text):
        notes.append(f"{where} has an emoji. Say it in words.")


def kept_words(subs, beats, section_text, notes):
    """A subject whose reference leads keeps every look part not set as a change. Your words naming a kept part restate or
    contradict the reference: flag them, and say which field changes that part instead."""
    for n, s in subs.items():
        if not leads(s):
            continue
        kept = [a for a in ATTR_NAMES if not s[a] and ATTR_WORDS.get(a)]
        texts = [(f"Beat line {b.line}", " ".join((b.verb, b.obj, b.manner, b.target, b.text)))
                 for b in beats if b.kind != "cut" and (n in b.who or f"S{n}" in " ".join((b.text, b.obj, b.target)))]
        texts += [("Section text", section_text or "")] if len(subs) == 1 else []
        for where, t in texts:
            words = set(re.findall(r"[a-z-]+", t.lower()))
            for a in kept:
                hit = sorted(words & set(ATTR_WORDS[a].split()))
                if hit:
                    notes.append(f"Subject {n} keeps their {ATTR_NAMES[a]} from <{s['source']}>, but {where} says "
                                 f"'{hit[0]}'. Words that restate or contradict a kept look fight the reference; set the "
                                 f"subject's {a} field to change it instead.")

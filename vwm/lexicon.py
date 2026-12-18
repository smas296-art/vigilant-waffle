"""Words -> traits, so your own nouns and verbs join the web; and the few verb forms the beats need.

traits_of("a neon-lit alley in the rain") -> {"urban", "night", "wet", "exterior", "neon"}
"""
import re

# keyword (a word start) -> traits. Kept short and broad on purpose: it only has to place your own words near the
# options in web/graph.json that share their traits.
KEYWORDS = {
    "rain": "wet grey", "drizzl": "wet grey", "storm": "wet grey wild", "puddle": "wet", "wet": "wet", "flood": "wet water", "tunnel": "interior urban dark",
    "snow": "cold white", "ice": "cold", "frost": "cold", "winter": "cold",
    "fog": "fog grey soft", "mist": "fog soft", "haz": "soft",
    "night": "night dark", "midnight": "night dark", "moon": "night dark", "neon": "night urban neon",
    "candle": "dark warm interior", "dusk": "dusk warm", "sunset": "dusk warm", "dawn": "dawn soft",
    "sunrise": "dawn warm", "noon": "day bright", "midday": "day bright", "sun": "day bright warm", "morning": "day soft",
    "city": "urban", "street": "urban exterior", "alley": "urban exterior", "rooftop": "urban exterior",
    "subway": "urban interior", "market": "urban busy", "office": "interior urban", "car": "urban",
    "forest": "nature exterior", "wood": "nature", "tree": "nature", "field": "nature exterior open",
    "mountain": "nature exterior cold open", "beach": "nature exterior open water", "sea": "water open",
    "ocean": "water open", "lake": "water nature", "river": "water nature", "desert": "dry hot open exterior",
    "room": "interior", "kitchen": "interior warm", "cafe": "interior warm urban", "bar": "interior night urban",
    "library": "interior quiet", "workshop": "interior", "studio": "interior", "home": "interior warm",
    "church": "interior quiet", "space": "scifi dark", "ship": "water", "train": "urban",
    "run": "kinetic", "chase": "kinetic tense", "fight": "kinetic tense", "danc": "kinetic joyful",
    "jump": "kinetic", "sprint": "kinetic", "race": "kinetic", "fall": "kinetic",
    "walk": "calm", "sit": "calm still", "stand": "still", "wait": "still calm", "sleep": "still calm quiet",
    "watch": "still", "read": "still quiet interior", "cry": "sad", "laugh": "joyful", "smil": "joyful",
    "whisper": "quiet intimate", "shout": "tense loud", "hug": "intimate warm", "kiss": "intimate",
    "fear": "tense", "dread": "tense dark", "tense": "tense", "calm": "calm", "quiet": "quiet calm",
    "joy": "joyful", "happy": "joyful", "sad": "sad", "lonel": "sad quiet", "dream": "soft dreamy",
    "anime": "drawn", "cartoon": "drawn", "animat": "drawn", "film": "filmic", "documentar": "real handheld",
    "noir": "dark night tense filmic",
}
_KEYS = sorted(KEYWORDS, key=len, reverse=True)
_WORD_START = re.compile(r"[a-z]+")


def traits_of(text):
    """The traits your own words carry: every word that starts with a keyword adds that keyword's traits."""
    out = set()
    for w in _WORD_START.findall((text or "").lower()):
        for k in _KEYS:
            if w.startswith(k):
                out.update(KEYWORDS[k].split())
                break
    return out


# ---------- verbs: a beat's verb is written in the third person ("opens"); a phase needs its other forms ----------
IRREGULAR = {"is": ("be", "being"), "has": ("have", "having"), "does": ("do", "doing"), "goes": ("go", "going"),
             "dies": ("die", "dying"), "lies": ("lie", "lying"), "ties": ("tie", "tying"), "sees": ("see", "seeing"),
             "flees": ("flee", "fleeing")}
VOWELS = "aeiou"
DOUBLE = set("stop step drop shop grab plan skip slip trip swim spin grin chat clap snap flip wrap drag drum hum "
             "nod jog plod trot scan stir spit knit chop mop rob sob hug tug shrug".split())


def base_form(verb):
    """opens -> open, watches -> watch, cries -> cry, goes -> go. A verb that does not end in s is taken as given."""
    v = verb.strip()
    low = v.lower()
    if low in IRREGULAR:
        return IRREGULAR[low][0]
    if low.endswith("ies") and len(low) > 4:
        return v[:-3] + "y"
    if re.search(r"(ss|sh|ch|x|z|o)es$", low):
        return v[:-2]
    if low.endswith("s") and not low.endswith("ss"):
        return v[:-1]
    return v


def gerund(verb):
    """opens -> opening, runs -> running, smiles -> smiling, dies -> dying."""
    low = verb.strip().lower()
    if low in IRREGULAR:
        return IRREGULAR[low][1]
    b = base_form(verb)
    bl = b.lower()
    if bl.endswith("ie"):
        return b[:-2] + "ying"
    if bl.endswith("e") and not bl.endswith(("ee", "ye", "oe")) and len(bl) > 2:
        return b[:-1] + "ing"
    # one short syllable ending consonant-vowel-consonant doubles its last letter: run -> running, stop -> stopping
    if bl in DOUBLE or (len(bl) == 3 and bl[-1] not in VOWELS + "wxy" and bl[-2] in VOWELS and bl[-3] not in VOWELS):
        return b + b[-1] + "ing"
    return b + "ing"


PHASES = ("", "starts", "keeps", "stops", "finishes")


def phased(verb, phase):
    """The verb with its phase: starts -> "starts to open", keeps -> "keeps opening", stops -> "stops opening"."""
    if not phase:
        return verb
    if phase == "starts":
        return "starts to " + base_form(verb)
    return f"{phase} {gerund(verb)}"


# words that belong to one part of a person's look: a kept part named in your own words is flagged (check.py)
ATTR_WORDS = {
    "face": "face eyes eye nose lips mouth beard moustache mustache freckles wrinkles cheeks jaw brows eyebrows",
    "hair": "hair haired blonde blond brunette redhead bald braid braids ponytail curls curly bangs fringe bun",
    "body": "tall short slim slender heavyset muscular stocky petite lanky broad-shouldered chubby thin",
    "outfit": "coat jacket dress shirt suit raincoat hoodie sweater skirt jeans trousers uniform robe gown scarf hat cap boots",
    "props": "holding carrying clutching umbrella bag satchel",
    "marks": "scar scars tattoo tattoos birthmark freckled",
    "colours": "",
    "voice": "voice",
}

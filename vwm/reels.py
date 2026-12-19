"""The reels: a clip planned from a few picks. A reel is a run of shot roles (a full view, a close-up, the details...);
the plan picks how many fit the clip's seconds and pace, words each one for the kind of thing Subject 1 is, and picks
each camera from the moves that suit the role, leaning toward the ones that fit the scene. The plan is beats text
(vwm/beats.py), so it is written, checked and edited like beats you typed.

    plan("showcase", "person", "steady", 10.1, seed=0) -> (the beats text, one why line a shot)

The words name where to look and what moves, never what Subject 1 looks like: in full reference the picture says that.
"""
import random
import zlib

from .lexicon import KINDS

OFF = "(off)"
PACES = ("calm", "steady", "brisk")
PACE_FACTOR = {"calm": 1.3, "steady": 1.0, "brisk": 0.75}
MIN_SHOT = 1.2  # seconds: a planned shot is never shorter

# reel -> (seconds a shot at a steady pace, the traits it brings to the scene, [(role, rank)] in running order).
# With fewer shots than roles, the lowest ranks stay.
REELS = {
    "trailer": (2.0, "", [("opening", 2), ("detail", 7), ("signal", 4), ("launch", 3),
                          ("act_close", 6), ("pivot", 5), ("hero", 1)]),
    "suspense": (2.1, "", [("watch", 2), ("detail", 4), ("signal", 3), ("low", 5), ("hero", 1)]),
    "pursuit": (1.8, "", [("launch", 2), ("act", 5), ("act_close", 4), ("pivot", 3), ("rush", 6), ("stop", 1)]),
    "luxury reveal": (2.4, "", [("detail", 2), ("side", 4), ("low", 3), ("unveil", 1)]),
    "showcase": (2.0, "", [("full", 1), ("close", 2), ("detail", 3), ("low", 4), ("side", 6), ("wide", 7), ("approach", 5)]),
    "reveal": (2.0, "", [("detail", 1), ("close", 3), ("low", 4), ("side", 5), ("unveil", 2)]),
    "in action": (1.7, "kinetic", [("enter", 1), ("act", 2), ("act_close", 4), ("pivot", 5), ("stop", 3)]),
    "portrait": (3.0, "calm intimate", [("hold", 1), ("close", 2), ("detail", 4), ("side", 5), ("rest", 3)]),
    "one take": (99.0, "", [("orbit", 1)]),
}
REEL_TIPS = {
    "trailer": "Subject 1 hears a cue, moves into action and takes the final frame; the camera and light lead for still subjects",
    "suspense": "Hold the opening, tighten the cuts and end on a silent look.",
    "pursuit": "Build speed across the frame, change direction and hold the stop.",
    "luxury reveal": "Start with texture and profile, then linger on the full reveal.",
    "showcase": "Subject 1 from every side: the full view, a close-up, the details, a low angle, and a last walk in",
    "reveal": "the details first, the whole of Subject 1 last",
    "in action": "Subject 1 moving: in, at full pace, close, a turn, and a stop",
    "portrait": "few, long, quiet shots that stay close",
    "one take": "a single unbroken shot that travels all the way around Subject 1",
    OFF: "no reel: one shot from the Scene's framing, camera move and action, or your own beats",
}

# role -> framing by kind ("*" is the rest), what Subject 1 does by kind, and its cameras: (move, speed, amount, what
# the view shows, words added to what Subject 1 does, the kinds it suits or None for all). The first camera is the
# classic one.
_ALL = None
_MOVERS = ("person", "animal", "vehicle")
_STILL = ("object", "place")
ROLES = {
    "full": {
        "framing": {"*": "full shot of S1", "place": "wide shot of S1"},
        "who": {"person": "S1 stands at ease, in full view from top to bottom, and turns slowly toward the camera",
                "animal": "S1 stands alert, in full view from head to tail, and turns slowly toward the camera",
                "vehicle": "S1 sits parked at a slight angle, in full view from front to back",
                "object": "S1 rests on a plain surface, in full view from top to bottom",
                "place": "S1 stands in full view, from the ground to its highest point"},
        "cams": [("arc shot", "slow", "", {"*": "the light slides across S1 as the view comes around, so the whole silhouette, every colour and every surface shows in turn",
                                           "person": "the light slides across S1 as the turn goes on, so the whole silhouette, every colour and every surface shows in turn",
                                           "animal": "the light slides across S1 as the turn goes on, so the whole silhouette, every colour and every surface shows in turn"}, "", _ALL),
                 ("push in", "slow", "small", "the frame closes in gently, and the whole outline of S1 stays sharp against the setting", "", _ALL),
                 ("static shot", "", "", "the frame holds steady, so every colour and every surface of S1 can be taken in at once", "", _ALL)],
    },
    "close": {
        "framing": {"*": "close-up of S1", "vehicle": "close-up of the front of S1", "place": "closer view of the front of S1"},
        "who": {"person": "S1 looks straight into the lens, holds the look for a moment, then glances away",
                "animal": "S1 looks straight into the lens, holds still for a moment, then turns its head away",
                "vehicle": "S1 sits still as its front fills the frame",
                "object": "S1 rests in place as it fills the frame",
                "place": "S1 fills the frame from edge to edge"},
        "cams": [("push in", "slow", "small", "the frame stays close and steady, sharp enough to read each small feature exactly as it is", "", _ALL),
                 ("static shot", "", "", "the frame holds close and still, and each small feature shows exactly as it is", "", _ALL),
                 ("arc shot", "slow", "small", "the view drifts a little to one side, so the light picks out each small feature in turn", "", _ALL)],
    },
    "detail": {
        "framing": {"*": "extreme close-up of S1's finest details"},
        "who": {},
        "cams": [("pan right", "slow", "small", "the view glides over textures, edges and markings one after another, each crisp and in focus, with the background soft behind them", "", _ALL),
                 ("tilt down", "slow", "small", "the view travels down over textures, edges and markings, each crisp and in focus, with the background soft behind them", "", _ALL),
                 ("push in", "slow", "small", "the view moves closer to one small part of S1, until its texture and its edges fill the frame, crisp and in focus", "", _ALL)],
    },
    "low": {
        "framing": {"*": "low-angle shot of S1"},
        "who": {"person": "S1 holds still, poised", "animal": "S1 holds still, alert", "vehicle": "S1 sits still",
                "object": "S1 rests in place", "place": "S1 towers overhead"},
        "cams": [("tilt up", "slow", "", "seen from below, S1 fills the frame and stands out clearly against the setting", ", as the view rises from the ground to the very top", _ALL),
                 ("push in", "slow", "small", "seen from below, S1 looms larger and stands out clearly against the setting", ", as the view moves in from below", _ALL),
                 ("static shot", "", "", "seen from below, S1 fills the frame and stands out clearly against the setting", "", _ALL)],
    },
    "side": {
        "framing": {"*": "side view of S1", "person": "medium shot of S1 in profile", "animal": "medium shot of S1 in profile"},
        "who": {"person": "S1 turns to one side and holds the pose", "animal": "S1 turns to one side and holds still",
                "vehicle": "S1 sits side-on to the camera", "object": "S1 rests side-on to the camera",
                "place": "S1 stretches across the frame"},
        "cams": [("truck right", "slow", "", "the view slides along S1 from one end to the other, and the outline shows clean against the background", "", _ALL),
                 ("static shot", "", "", "the outline of S1 shows clean against the background, from the front edge to the back", "", _ALL),
                 ("pan left", "slow", "small", "the view drifts along the outline of S1, clean against the background", "", _ALL)],
    },
    "wide": {
        "framing": {"*": "wide establishing shot of S1 in the setting"},
        "who": {"person": "S1 stands small in the frame, with the whole setting around",
                "animal": "S1 stands small in the frame, with the whole setting around",
                "vehicle": "S1 sits small in the frame, with the whole setting around",
                "object": "S1 rests small in the frame, with the whole setting around",
                "place": "S1 stands in the distance, with the land spread around it"},
        "cams": [("static shot", "", "", "the setting shows whole and wide, and S1 is still easy to pick out by shape and colour", "", _ALL),
                 ("pull out", "slow", "", "the frame widens until the setting shows whole, and S1 is still easy to pick out by shape and colour", "", _ALL),
                 ("pedestal up", "slow", "small", "the view rises a little, and the setting spreads out behind S1", "", _ALL)],
    },
    "approach": {
        "framing": {"*": "medium shot of S1", "place": "wide shot of S1"},
        "who": {"person": "S1 walks toward the camera, slows down and stops",
                "animal": "S1 trots toward the camera, slows down and stops",
                "vehicle": "S1 rolls toward the camera, slows down and stops",
                "object": "S1 rests in place, steady at the centre of the frame",
                "place": "S1 stands at the centre of the frame"},
        "cams": [("pull out", "slow", "", "the setting opens up around S1 as the frame widens, and S1 stays the clear centre of the picture until the end", "", _ALL),
                 ("static shot", "", "", "the frame holds steady, and S1 stays the clear centre of the picture until the end", "", _ALL)],
    },
    "unveil": {
        "framing": {"*": "full shot of S1", "place": "wide shot of S1"},
        "who": {"person": "S1 steps back into full view and stands at ease",
                "animal": "S1 steps back into full view and stands alert",
                "vehicle": "S1 sits in full view at last, from front to back",
                "object": "S1 rests in full view at last, from top to bottom",
                "place": "S1 stands in full view at last, from the ground to its highest point"},
        "cams": [("pull out", "slow", "", "the frame widens until the whole of S1 shows at once, every part seen before now in its place", "", _ALL),
                 ("arc shot", "slow", "", "the view comes around S1, and every part seen before now shows in its place", "", _ALL)],
    },
    "enter": {
        "framing": {"*": "wide shot of S1"},
        "who": {"person": "S1 strides into view from one side", "animal": "S1 bounds into view from one side",
                "vehicle": "S1 drives into view from one side", "object": "S1 starts to turn slowly on the spot",
                "place": "S1 stands as the light shifts across it"},
        "cams": [("tracking shot", "", "", "the camera keeps pace, and S1 stays sharp while the setting moves past", "", _MOVERS),
                 ("pan right", "", "", "the view follows S1 across the frame", "", _MOVERS),
                 ("static shot", "", "", "the frame holds still while S1 crosses it", "", _MOVERS),
                 ("arc shot", "", "", "the view circles S1 at an even pace", "", _STILL),
                 ("push in", "", "", "the frame moves steadily toward S1", "", _STILL)],
    },
    "act": {
        "framing": {"*": "medium shot of S1"},
        "who": {"person": "S1 picks up speed and moves with purpose", "animal": "S1 breaks into a run, low and fast",
                "vehicle": "S1 accelerates, wheels turning fast", "object": "S1 keeps turning, steady and even",
                "place": "S1 stands firm as wind moves through everything around it"},
        "cams": [("tracking shot", "", "", "the camera tracks alongside, and S1 holds the centre of the frame", "", _MOVERS),
                 ("truck left", "", "", "the view travels beside S1, level and close", "", _MOVERS),
                 ("arc shot", "", "", "the view circles on, and each side of S1 passes in turn", "", _STILL),
                 ("push in", "", "", "the frame closes in as the motion builds", "", _ALL)],
    },
    "act_close": {
        "framing": {"*": "close-up of S1 in motion", "object": "close-up of S1", "place": "close-up of S1"},
        "who": {"person": "S1 keeps moving, focused on what lies ahead", "animal": "S1 keeps running, focused on what lies ahead",
                "vehicle": "S1 holds its speed, steady on its line", "object": "S1 turns on, catching the light",
                "place": "S1 holds still while small things move around it"},
        "cams": [("tracking shot", "", "", "the frame stays tight on S1, sharp against a background that streaks past", "", _MOVERS),
                 ("push in", "", "small", "the frame presses closer, and every small movement shows clearly", "", _ALL),
                 ("static shot", "", "", "the frame holds tight, and every small movement shows clearly", "", _ALL)],
    },
    "pivot": {
        "framing": {"*": "low-angle shot of S1"},
        "who": {"person": "S1 turns sharply and changes direction", "animal": "S1 turns sharply and changes direction",
                "vehicle": "S1 swings through a wide turn", "object": "S1 slows its turn",
                "place": "S1 catches a change in the light"},
        "cams": [("pan left", "", "", "the view swings with the turn and keeps S1 in the frame", "", _MOVERS),
                 ("arc shot", "", "", "the view sweeps around S1 as the turn goes on", "", _ALL),
                 ("static shot", "", "", "seen from below, S1 passes close and fills the frame for a moment", "", _MOVERS)],
    },
    "stop": {
        "framing": {"*": "medium shot of S1"},
        "who": {"person": "S1 slows to a stop and stands still, breathing steadily",
                "animal": "S1 slows to a stop and stands still, alert",
                "vehicle": "S1 brakes to a smooth stop", "object": "S1 comes to rest",
                "place": "S1 stands quiet as everything around it settles"},
        "cams": [("push in", "slow", "small", "the frame eases in as the motion ends, and S1 holds the centre of the picture", "", _ALL),
                 ("static shot", "", "", "the frame holds as the motion ends, and S1 stays at the centre of the picture", "", _ALL)],
    },
    "hold": {
        "framing": {"*": "medium shot of S1"},
        "who": {"person": "S1 stands quietly and breathes, almost still", "animal": "S1 sits quietly, almost still",
                "vehicle": "S1 sits quiet and still", "object": "S1 rests quiet and still", "place": "S1 stands quiet and still"},
        "cams": [("static shot", "", "", "the frame holds, and small movements of light and air are the only change", "", _ALL),
                 ("push in", "slow", "small", "the frame eases closer, so slowly that it is barely felt", "", _ALL)],
    },
    "rest": {
        "framing": {"*": "close-up of S1"},
        "who": {"person": "S1 slowly turns away and stays there", "animal": "S1 slowly lowers itself and settles",
                "vehicle": "S1 sits still as the light fades across it", "object": "S1 rests as the light fades across it",
                "place": "S1 stands as the light fades across it"},
        "cams": [("pull out", "slow", "", "the frame draws back gently and lets the setting return around S1", "", _ALL),
                 ("static shot", "", "", "the frame holds on S1 until the end", "", _ALL)],
    },
    "orbit": {
        "framing": {"*": "full shot of S1", "place": "wide shot of S1"},
        "who": {"person": "S1 stands at ease, in full view from top to bottom",
                "animal": "S1 stands alert, in full view from head to tail",
                "vehicle": "S1 sits parked, in full view from front to back",
                "object": "S1 rests on a plain surface, in full view from top to bottom",
                "place": "S1 stands in full view, from the ground to its highest point"},
        "cams": [("arc shot", "slow", "large", "the camera travels all the way around S1 in one unbroken move, and the front, each side and the back show in turn | the light shifts across every colour and every surface as the view comes around, while the setting slides past behind, soft and out of focus | the move ends where it began, on the front of S1, sharp and steady, with the whole outline clear against the setting", "", _ALL)],
    },
}


# What Subject 1 does when its posture is held from the reference: the same beats with no posture named, so the words
# do not pull it toward standing, sitting or walking upright. Only for a person or an animal: the lines of a vehicle,
# an object or a place name no posture to begin with. Roles left out keep their usual line.
HELD = {
    "full": "S1 keeps its own posture, in full view from end to end, and turns slowly toward the camera",
    "low": "S1 holds still in its own posture",
    "side": "S1 turns to one side, its posture unchanged",
    "wide": "S1 is small in the frame, its posture unchanged, with the whole setting around",
    "approach": "S1 moves toward the camera in its own way of moving, slows down and stops",
    "unveil": "S1 comes back into full view, its posture unchanged",
    "enter": "S1 moves into view from one side, in its own way of moving",
    "act": "S1 picks up speed, moving in its own way",
    "pivot": "S1 turns sharply and changes direction, its posture unchanged",
    "stop": "S1 slows to a stop and holds still in its own posture",
    "hold": "S1 stays quietly in its own posture, almost still",
    "rest": "S1 slowly turns away, its posture unchanged",
    "orbit": "S1 keeps its own posture, in full view from end to end",
}


# Each trailer has one sound motif, introduced in the opening and resolved on the final cut.
# Keep it in beats so the user can change or remove it without rebuilding the reel.
MOTIFS = (
    ("a low pulse breaks the silence", "the pulse quickens", "one deep impact rings out and fades"),
    ("a single clear note hangs in the air", "a second note rises underneath it", "the two notes resolve together"),
    ("a quiet ticking begins", "the ticking races", "the ticking cuts to silence"),
)
ROLES.update({
    "opening": {
        "framing": ROLES["full"]["framing"],
        "who": {**ROLES["full"]["who"], "person": "S1 stands at ease in profile, just inside the frame",
                "animal": "S1 pauses in profile, alert"},
        "cams": [("push in", "slow", "small", "the outline of S1 separates from the background", "", _ALL),
                 ("arc shot", "slow", "small", "a sliver of light catches the edge of S1", "", _ALL)],
    },
    "signal": {
        "framing": ROLES["close"]["framing"],
        "who": {"person": "S1 glances sharply to the right, attention caught by something out of frame",
                "animal": "S1 turns toward a movement off screen to the right",
                "vehicle": "S1 starts forward, heading to the right",
                "object": "S1 catches a shifting reflection", "place": "S1 falls briefly into shadow"},
        "cams": [("arc shot", "slow", "small", "the background softens behind S1", "", _ALL),
                 ("push in", "", "small", "the edges of the frame fall out of focus", "", _ALL)],
    },
    "launch": {
        "framing": {"*": "wide shot of S1"},
        "who": {"person": "S1 strides to the right and breaks into a run",
                "animal": "S1 bounds to the right", "vehicle": "S1 accelerates across the frame to the right",
                "object": "S1 begins to turn in place", "place": "S1 comes into full view as the light returns"},
        "cams": ROLES["act"]["cams"],
    },
    "hero": {
        "framing": {"*": "medium shot of S1", "place": "wide shot of S1"},
        "who": {"person": "S1 faces the lens and holds the gaze until the cut",
                "animal": "S1 holds still, looking straight into the lens",
                "vehicle": "S1 rests at an angle to the camera", "object": "S1 rests in full view",
                "place": "S1 fills the horizon"},
        "cams": [("push in", "slow", "small", "the final frame settles with S1 at its centre", "", _ALL),
                 ("static shot", "", "", "the final frame holds on S1", "", _ALL)],
    },
})
HELD.update({"opening": "S1 keeps its own posture, in full view", "signal": "S1 remains poised, its posture unchanged",
             "launch": "S1 moves to the right in its own way", "hero": "S1 keeps its own posture at the centre of the frame"})


ROLES["watch"] = {
    "framing": ROLES["wide"]["framing"], "who": ROLES["wide"]["who"],
    "cams": [("static shot", "", "", "a shadow edges into the frame behind S1", "", _ALL)],
}
ROLES["rush"] = {
    "framing": {"*": "wide shot of S1"},
    "who": {"person": "S1 races back across the frame", "animal": "S1 darts past the camera",
            "vehicle": "S1 speeds past the camera", "object": "S1 completes its turn",
            "place": "S1 emerges as the shadow passes"},
    "cams": [("tracking shot", "fast", "", "the background streaks past", "", _MOVERS),
             ("pull out", "fast", "", "the view opens out around S1", "", _STILL)],
}
HELD.update(watch=HELD["wide"], rush="S1 moves past the camera in its own way")

# Relative weights divide only the time left after reserving MIN_SHOT for every cut.
RHYTHMS = {
    "suspense": ({"watch": 6, "detail": 4, "signal": 3, "low": 1, "hero": 2},
                 {"watch": "a distant knock echoes", "signal": "two knocks sound much closer", "hero": "absolute silence"}),
    "pursuit": ({"launch": 3, "act": 2, "act_close": 1, "pivot": 1, "rush": 1, "stop": 6},
                {"launch": "a dry drumbeat begins", "pivot": "the beat doubles", "stop": "a final beat drops into silence"}),
    "luxury reveal": ({"detail": 2, "side": 2, "low": 1, "unveil": 6},
                      {"detail": "a soft glassy chime", "unveil": "a warm sustained chord blooms and fades"}),
}


def _cuts(reel, roles, seconds):
    if reel not in RHYTHMS:
        return [None] * len(roles)
    weights = [RHYTHMS[reel][0][role] for role in roles]
    minimum = round(MIN_SHOT * 10)
    spare = max(0, int(seconds * 10) - minimum * len(roles))
    return [(minimum * i + round(spare * sum(weights[:i]) / sum(weights))) / 10 for i in range(len(roles))]


def _lines():
    out = set(HELD.values()) | {"sound: a single low note fades away"}
    out.update("sound: " + cue for _, cues in RHYTHMS.values() for cue in cues.values())
    out.update("sound: " + cue for motif in MOTIFS for cue in motif)
    for r in ROLES.values():
        out.update(r["who"].values())
        for _, _, _, view, tail, _ in r["cams"]:
            views = [view] if isinstance(view, str) else list(view.values())
            out.update(x for v in views for x in v.split(" | "))
            out.update(w + tail for w in list(r["who"].values()) + list(HELD.values()) if tail)
    return out


LINES = _lines()  # every beat line a plan can hold


def is_planned(line):
    """A beats line the planner wrote, untouched: it says nothing about what you want, so it adds nothing to the scene."""
    return line.strip().lstrip(".").strip() in LINES


def count(reel, pace, seconds):
    """How many shots: the clip's seconds over the reel's shot length at this pace, within what the reel has."""
    base, _, roles = REELS[reel]
    n = round(seconds / (base * PACE_FACTOR[pace]))
    return max(1, min(n, len(roles), int(seconds / MIN_SHOT) or 1))


def roles_of(reel, n):
    """The n roles that stay, in running order."""
    roles = REELS[reel][2]
    keep = {r for r, _ in sorted(roles, key=lambda x: x[1])[:n]}
    return [r for r, _ in roles if r in keep]


def _by(d, kind):
    return d if isinstance(d, str) else d.get(kind, d.get("*", ""))


def pace_of(scene):
    """The pace a scene asks for: brisk when two or more things in it move, calm when everything in it is quiet, else
    steady. -> (pace, why)"""
    src = getattr(scene, "src", {}) or {}
    fast = sorted(t for t in ("kinetic", "busy", "wild") if t in src)
    slow = sorted(t for t in ("calm", "still", "quiet", "sad", "dreamy", "soft") if t in src)
    if sum(len(src[t]) for t in fast) >= 2 and len(fast) * 2 > len(slow):
        return "brisk", "the scene is " + ", ".join(fast)
    if len(slow) >= 4 and not fast:
        return "calm", "the scene is " + ", ".join(slow[:4])
    return "steady", "nothing in the scene pulls it faster or slower"


def plan(reel, kind="person", pace="steady", seconds=10.1, seed=0, scene=None, graph=None, classic=False, held=False):
    """-> (beats text, [a why line for each shot]). classic: every shot takes its first camera (the pinned default).
    held: Subject 1 holds its posture from the reference, so no beat names one."""
    kind = kind if kind in KINDS else "person"
    lines, why, last = [], [], None
    moves = {o.t: o for o in (graph.lists.get("move", []) if graph else [])}
    roles = roles_of(reel, count(reel, pace, seconds))
    starts = _cuts(reel, roles, seconds)
    for i, role in enumerate(roles):
        r = ROLES[role]
        cams = [c for c in r["cams"] if c[5] is None or kind in c[5]] or r["cams"]
        scored = []
        for j, c in enumerate(cams):
            fit, traits = (scene.fit(moves[c[0]]) if scene is not None and c[0] in moves else (0, []))
            scored.append((c, (2.0 if j == 0 else 1.0) * (1 + fit) ** 2, traits))
        pool = [x for x in scored if x[0][0] != last] or scored  # the same move twice running reads as one shot
        if classic:
            cam, _, traits = scored[0]
        else:
            rng = random.Random(seed * 104_729 + zlib.crc32(f"{reel}{role}".encode()))
            x, total = rng.random() * sum(w for _, w, _ in pool), 0.0
            cam, _, traits = pool[-1]
            for c, w, tr in pool:
                total += w
                if x <= total:
                    cam, traits = c, tr
                    break
        move, speed, amount, view, tail, _ = cam
        last = move
        if pace == "brisk" and speed == "slow":
            speed = ""
        head = ", ".join(x for x in (_by(r["framing"], kind), move, speed, amount) if x)
        cut = "cut: " if starts[i] is None else f"cut {starts[i]:.1f}: "
        lines.append((cut if i else "shot: ") + head)
        who = HELD[role] if held and role in HELD and kind in ("person", "animal") else _by(r["who"], kind)
        if who:
            lines.append(who + tail)
        lines += [". " + x for x in _by(view, kind).split(" | ")]  # " | " parts a view into sentences
        if reel in RHYTHMS and role in RHYTHMS[reel][1]:
            lines.append("sound: " + RHYTHMS[reel][1][role])
        if reel == "trailer" and role in ("opening", "launch", "hero"):
            cue = {"opening": 0, "launch": 1, "hero": 2}[role]
            motif = MOTIFS[seed % len(MOTIFS)]
            lines.append("sound: " + (motif[cue] if i or role == "opening" else "a single low note fades away"))
        why.append(f"Shot {i + 1}: {role.replace('_', ' ')}, {move}" + (f" (fits {scene.because(traits)})" if traits else ""))
    return "\n".join(lines), why

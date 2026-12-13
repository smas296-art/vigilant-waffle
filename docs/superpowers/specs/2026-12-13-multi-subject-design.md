# Multi-subject scenes: picture ties, positions, interaction targets, dialogue format

Approved by the user in chat ("full steam ahead, fully approved") after the review of how the node handles an
input image with several interacting people. Short design (a focused change to existing code).

## Why
With two or more people, the node wrote prompts H3 can misread: only subject 1 was tied to the input picture
("the subject in <Picture 1>"), others looked like new people ("A man ..."), "the other subject" named nobody
when three were present, and spoken lines didn't follow MiniMax's format. The checker said "No problems found".

## Official format (MiniMax guides, checked 2026-12-13)
- Image/text modes (base guide): `The young woman with a quiet, breathy voice (S1) says: <d>[English] ...</d>`;
  joint: `The two children (S1,S2) shout together, <d>...`; identifying phrase and ID go outside `<d>`; on a
  speaker's first line give enough to fix their identity (type, age, gender, pitch, timbre, rate, accent).
  Case 2 names a subject as "the young woman shown in <Picture 1>".
- Full reference (ref guide): `<Subject 4> (S2) says in a casual young male voice, <d>...` — comma, no colon.
  Subjects may be told apart by position ("From the left, <Subject 4> ..."); interactions may use labels.

## Design
Per subject (all modes): `position` = (none), on the left, on the right, in the center, in the foreground,
in the background; `voice` = (none) or a voice phrase from prompt_options.json. Per shot and subject:
`target` = (auto), Subject 1..3, used when the action says "the other subject".

Names, non-ref modes (ident = the identity word, e.g. "woman"):
- In image modes (i2va, fl2va, l2va) a subject is in a picture when its source is Picture 1 (Picture 1 or 2 in
  fl2va), or it is subject 1 with source (none) (today's meaning). First mention: `the {ident} shown in <Picture k>`,
  or `the {ident} {position} of <Picture k>`; then ", state, prop" as today.
- Otherwise first mention: today's full description, plus `, {position} of the frame` when set.
- Later mentions: `the {ident}` or `the {ident} {position}`.
- Full reference keeps `<Subject N>` everywhere; a picture/video definition with a position reads
  `the {ident} {position} of <Picture k>` (fully_preserved) instead of `shown in`.

Targets: "the other subject" in an action becomes the target's name (`<Subject N>` in Full reference, else its
first or later mention). (auto) picks the only other subject in the shot; otherwise the phrase stays and a warning
says to pick one.

Dialogue: base `{Name}[ with a {voice} voice] (S{j}) says: <d>...</d>` (voice on the speaker's first line only;
Name = later mention); ref `<Subject N> (S{j}) says[ in a {voice} voice], <d>...</d>`; joint "S1,S2":
`{A} and {B} (S1,S2) say together: ` (base) / `, ` (ref). A speaker slot with no identity keeps `(S{j}) says: `.

Checker (warn level; "isn't in this shot" is a note that never blocks, since the voice may be off-screen):
speaker not in the shot; speaker with no identity; two subjects with the same identity and position (Full reference:
also the same picture/video source) — "H3 can't tell them apart"; "the other subject" with 0 or 2+ others; a
target that is themselves, empty, or not in the shot; an image-mode source the mode doesn't have.

## Constraints
- Builder preview == queued prompt (parity tests). Classic widgets append-only (new inputs after `length`).
- Old states and workflows load; prompts change only where this fixes them (dialogue lines; image-mode names).

## Left to the builder
Exact wording of warnings; where the new fields sit in the editor (subject card grid; next to each shot action).

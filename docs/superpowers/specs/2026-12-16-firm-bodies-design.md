# Firm bodies under clothes and cosmetics (wording 3)

## Problem
A person's build was one adjective before the identity ("a heavyset woman"), and every pick of clothes, hair, marks and
colours was chained after it. Later shots named them by the short name only ("the woman"). So an unusual or
disproportionate body was described loosely, and each extra look pick gave the body a smaller share of the description.

## Design
1. **Stronger options.** A new cast field, `subj{j}_proportions` ("Proportions", no dice), written as "with ...". The
   core list is empty; the new `bodies` pack (on for a new node) adds 24 proportions, 18 stronger builds, and 14 body
   shapes for animals and creatures (subject look).
2. **Body first** (`look2`, `ref_first` with `w >= 3`): for a person with a build or proportions set, the order is
   build + identity, proportions, hair, clothes, marks, colours, then "the clothes fitted to that build" when they wear
   something. Anyone else keeps the wording 2 text.
3. **Said again** (`body3`): from the second shot on, a person's own first sentence in each shot adds
   ", still <build>, with <proportions>". Not for someone tied to an input picture or a reference source: the picture
   holds their body.
4. **A note, not a cap** (`look_note`): a person with a body set and four or more look details (look, wardrobe, hair,
   marks, colours) gets a non-blocking note. Nothing is dropped.

## Compatibility
- `wording_of` now reads 1, 2 or 3. The editor saves 3. h3_ui passes the state's own wording, so a node saved with
  wording 2 keeps its prompt until it is saved again; the editor shows a note then, but only when a person has a build
  (otherwise the text is the same). tests/test_baseline.py still pins wording 1 and 2.
- Existing nodes keep their saved pack list, so they do not gain the bodies pack or its dice options.

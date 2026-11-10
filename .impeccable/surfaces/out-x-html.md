---
version: 1
slug: "out-x-html"
primary_target: "out/x.html"
related_targets: ["out/ride.js","out/report.js"]
---

# Surface brief: map viewer (out/x.html, the future pixelchennai.com)

Mode: Experience. The map is the work; chrome recedes. Built code-led (no image generation available).
Audience and job: Chennai people and diaspora finding and sharing their places; map and pixel-art fans exploring. Task: find a place (search, places list, pins), read about it, share a link, ride Mount Road.
Constraints: static HTML/JS on R2, OpenSeadragon 4.1, phones on mobile data, English and Tamil, fonts self-hosted. Report tool is local only. Visitor counts come from an endpoint (serve.py locally; production needs a Worker, not yet approved) and hide when there is no endpoint.

## Direction contract
THESIS: Chennai's own bilingual street-name boards are the interface's voice; refuses the generic dark map overlay with English-only labels.
OWN-WORLD: charcoal #201e1c pills and panels at near-opaque over the bright map, cream #f1e8d2 type, terracotta #c8452d for active state, gold #e9c46a for focus and live highlights, green #2d6a4f signboards with a thin cream inner rule, Tamil set above English; Baloo Thambi 2 for Tamil display, Mukta Malar for Tamil text, Hind Madurai for Latin text (lining digits), Silkscreen for the pixel logotype.
STORY: the visitor sees the city at once, recognises a place, opens its signboard card, and shares a link.
FIRST VIEWPORT: full-bleed map; top left a logotype chip with the visitor pill under it; top right a search pill and a labelled tool pill; a north-up locator bottom right. (2026-11-10: the owner dropped the bottom thumbnail strip, "showing places in two places is wasted real-estate"; places live in the left dock only.)
FORM: pinned by the owner in their words: "i like the UI of https://isometricseattle.fun/ a lot.. we can use our colors, but that is how UX should be, may be a little different, but taking inspiration", then "i think we need the best of both worlds. i like the total visitors and currently viewing count" (isometricistanbul.com); they chose the street-name-board signature. The roll was not run because the owner pinned the direction; seed: none (unavailable).
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Two audiences, weighted equally:
- Chennai people, locally and in the diaspora, who come to find their own neighbourhood, school, temple or beach, and to share a link to it.
- Map and pixel-art enthusiasts worldwide who browse illustrated isometric city maps for the craft and need enough context to understand what they are looking at.

Copy must explain enough for an outsider without talking down to someone who grew up there.

## Product Purpose
Isometric Chennai (live at pixelchennai.com) is a single explorable, deep-zoom pixel-art map of Greater Chennai, from Ennore Port in the north to Mahabalipuram in the south. Success is a visitor who finds a place they know, recognises it, lingers, and shares it.

## Positioning
The map is drawn from real data rather than imagined: OpenStreetMap and Overture building footprints, Google Open Buildings heights and Meta/WRI tree canopy drive a procedural isometric render, and an AI image model (Gemini Nano Banana 2.1) redraws it tile by tile in pixel-art style, checked against that render for drift. Open sea is a painted texture, not traced.

## Operating Context
- Static site: HTML/JS on Cloudflare R2 behind the pixelchennai.com domain, no build step. Viewer is OpenSeadragon 4.1 over DZI pyramids (procedural PNG layer and AI WebP layer at twice the resolution).
- Many visitors are on phones in Chennai, often on mobile data.
- Local review happens at http://127.0.0.1:8793 through serve.py, which also stores fault reports.

## Capabilities and Constraints
- Two map layers: AI art (default) and Procedural, toggleable.
- 32 named landmarks (out/meta_x.json, procedural image px) and about 2,900 named points of interest (data_x/pois.json, lon/lat).
- Mount Road ride (out/ride.js): a pixel cyclist rides Anna Salai with the camera following; links to a first-person street view prototype (out/fps.html).
- Fault reporting (out/report.js) exists for local review only; a public "report a mistake" is undecided.
- Visitor counts (total and live) are wanted; the static site has no backend yet, so production counts need a small Cloudflare Worker, which is undecided and needs approval before deploy.
- Nothing deploys to pixelchennai.com without the owner's explicit approval.

## Brand Commitments
- Name: Isometric Chennai; domain pixelchennai.com.
- Palette the owner named as "our colours": terracotta #c8452d, cream #f1e8d2, charcoal #201e1c, green #2d6a4f, gold #e9c46a.
- Place names appear in English and Tamil, and search matches both.
- References the owner admires for UX (inspiration, not to be copied): isometricseattle.fun (labelled toolbar, categorised places panel with numbered pins, place cards cut from the map, honest About) and isometricistanbul.com (clean pills, always-visible search, total and live visitor counter, place thumbnail strip).

## Evidence on Hand
- The map itself: out/tiles/chennai_ai_x5 (AI) and chennai_x5 (procedural); pictures of places are cut from these.
- Place blurbs: drafted by Claude from well-known facts, pending the owner's review; never present unreviewed claims as final.
- No visitor statistics exist yet; never show invented counts.

## Product Principles
1. The map is the experience; interface chrome stays small and out of its way.
2. Faithful to the real city: every name, position and fact must be checkable, and the About text says plainly what is traced and what is painted.
3. Local first: Tamil sits beside English, and Chennai's own places lead.
4. Fast on a phone on mobile data.

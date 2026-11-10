---
name: Isometric Chennai
description: Greater Chennai as one deep-zoom pixel-art map, with Chennai's own bilingual street-name boards as the interface voice.
colors:
  ink: "#201e1c"
  ink-2: "#2a2724"
  ink-3: "#3a3530"
  chrome: "rgba(32, 30, 28, .94)"
  line: "rgba(241, 232, 210, .14)"
  cream: "#f1e8d2"
  cream-2: "rgba(241, 232, 210, .72)"
  cream-3: "rgba(241, 232, 210, .5)"
  terra: "#c8452d"
  terra-2: "#d9573e"
  terra-ink: "#fff8ec"
  green: "#2d6a4f"
  sign-ink: "#fffaf0"
  gold: "#e9c46a"
  map-ground: "#cfc9bc"
typography:
  logotype:
    fontFamily: "'Pixel', 'Latin Text', monospace"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1
    letterSpacing: "0em"
  display:
    fontFamily: "'Tamil Display', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 600
    lineHeight: 1.25
  sign-caption:
    fontFamily: "'Tamil Display', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "12.5px"
    fontWeight: 600
    lineHeight: 1.3
  sign-label:
    fontFamily: "'Tamil Text', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.07em"
  headline:
    fontFamily: "'Tamil Text', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 700
    lineHeight: 1.2
  title:
    fontFamily: "'Tamil Text', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "14.5px"
    fontWeight: 600
    lineHeight: 1.3
  body-long:
    fontFamily: "'Tamil Text', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.6
  body:
    fontFamily: "'Tamil Text', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "lnum"
  group-heading:
    fontFamily: "'Tamil Text', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "0.08em"
  label:
    fontFamily: "'Tamil Text', 'Latin Text', 'Hind Madurai', system-ui, sans-serif"
    fontSize: "10.5px"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.01em"
rounded:
  tag: "5px"
  sign: "8px"
  inner: "10px"
  chip: "12px"
  panel: "16px"
  sheet: "18px"
  pill: "999px"
spacing:
  gap: "14px"
  gap-phone: "10px"
  cluster: "8px"
components:
  logo-chip:
    backgroundColor: "{colors.chrome}"
    textColor: "{colors.cream}"
    typography: "{typography.logotype}"
    rounded: "{rounded.chip}"
    padding: "9px 14px 8px"
  presence-pill:
    backgroundColor: "{colors.chrome}"
    textColor: "{colors.cream-2}"
    rounded: "{rounded.pill}"
    padding: "0 12px 0 10px"
    height: "30px"
  search-pill:
    backgroundColor: "{colors.chrome}"
    textColor: "{colors.cream}"
    rounded: "{rounded.pill}"
    padding: "0 12px 0 16px"
    height: "52px"
    width: "300px"
  tool-pill:
    backgroundColor: "{colors.chrome}"
    rounded: "{rounded.panel}"
    padding: "3px"
    height: "52px"
  tool:
    textColor: "{colors.cream-2}"
    typography: "{typography.label}"
    rounded: "{rounded.chip}"
    padding: "0 6px"
    width: "52px"
  tool-hover:
    backgroundColor: "{colors.ink-3}"
    textColor: "{colors.cream}"
  tool-pressed:
    backgroundColor: "{colors.terra}"
    textColor: "{colors.terra-ink}"
  tool-pressed-hover:
    backgroundColor: "{colors.terra-2}"
  pill-button:
    backgroundColor: "{colors.ink-3}"
    textColor: "{colors.cream}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "32px"
  pill-button-primary:
    backgroundColor: "{colors.terra}"
    textColor: "{colors.terra-ink}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "32px"
  pill-button-primary-hover:
    backgroundColor: "{colors.terra-2}"
  street-sign:
    backgroundColor: "{colors.green}"
    textColor: "{colors.cream}"
    rounded: "{rounded.sign}"
    padding: "14px 16px"
  number-plate:
    backgroundColor: "{colors.green}"
    textColor: "{colors.cream}"
    rounded: "{rounded.tag}"
    padding: "0 5px"
    height: "24px"
  number-plate-on-sign:
    backgroundColor: "{colors.cream}"
    textColor: "{colors.green}"
    rounded: "{rounded.tag}"
    size: "30px"
  map-pin:
    backgroundColor: "{colors.green}"
    textColor: "{colors.cream}"
    rounded: "{rounded.tag}"
    padding: "0 6px"
    height: "24px"
  map-pin-active:
    backgroundColor: "{colors.gold}"
    textColor: "{colors.ink}"
  dock:
    backgroundColor: "{colors.chrome}"
    textColor: "{colors.cream}"
    rounded: "{rounded.panel}"
    width: "360px"
  list-row:
    textColor: "{colors.cream}"
    rounded: "{rounded.inner}"
    padding: "8px"
  list-row-hover:
    backgroundColor: "{colors.ink-3}"
  thumb-card:
    backgroundColor: "{colors.ink-2}"
    textColor: "{colors.cream}"
    rounded: "{rounded.inner}"
    width: "150px"
  thumb-caption:
    backgroundColor: "{colors.green}"
    textColor: "{colors.cream}"
    typography: "{typography.sign-caption}"
    rounded: "{rounded.tag}"
    padding: "6px 8px 7px"
  toast:
    backgroundColor: "{colors.cream}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "9px 16px"
---

# Design System: Isometric Chennai

## Overview

**Creative North Star: "The Street-Name Board"**

The map is the work. Everything else is a small set of charcoal pills and panels pinned to the edges of a bright, full-bleed pixel-art city, and the one place the interface raises its voice is the place name, set the way Chennai sets it on its own streets: a green enamel board with a thin cream inner rule, Tamil above English. The chrome is near-opaque rather than glassy, so it reads cleanly over busy tiles without borrowing their colour.

Density is low at the edges and generous inside the dock. Colour is the owner's five named colours used by role, never decoratively: charcoal and cream are the chrome, green belongs to place names, terracotta marks what is pressed or primary, gold marks what is here, live or focused. Type is bilingual by construction: one font stack per role, with unicode-range deciding which face draws each script, so a single line of mixed Tamil and English renders in matched faces without markup.

**Key Characteristics:**
- Full-bleed map behind everything; chrome lives only at the four edges, the left dock and the bottom strip.
- Near-opaque charcoal chrome (94%) with a hairline cream border and a soft two-layer lift; no blur.
- Bilingual street-name boards for every named place: the 24px map pin, the thumbnail captions and the dock's card header.
- Self-hosted Tamil and Latin faces split by unicode-range; Silkscreen only in the logotype.
- Pixel art is always rendered pixelated, at the map and in every picture cut from it.
- One ease-out curve for all motion; everything stops under reduced motion.

## Colors

Five owner-named colours used strictly by role over a charcoal-and-cream chrome.

### Primary
- **Street-Board Green** (green): the face of every place-name board: map pins, number plates in the list, strip and search results, and the signboard card header. Never a button, never a background for chrome.
- **Board Lettering** (sign-ink): the slightly warmer white of the Tamil line on the signboard and on thumbnail captions.

### Secondary
- **Terracotta** (terra): the pressed state of a tool (Places, About, AI art when on) and the single primary action in a view ("Share this place"). Hover deepens to **Terracotta Lift** (terra-2). Text on terracotta is **Terracotta Paper** (terra-ink).

### Tertiary
- **Marigold Gold** (gold): focus rings, the live-visitor dot and its pulse, the active pin, the selected thumbnail's inset ring, the navigator's viewport box, matched characters in search results, text selection, links, the Tamil half of the logotype and of dock titles, and the "draft text" note.

### Neutral
- **Charcoal** (ink): the base of all chrome, the theme colour, toast text and the search spot label.
- **Charcoal Chrome** (chrome): charcoal at 94% opacity; the fill of every floating pill and panel.
- **Charcoal Raised** (ink-2): insets inside panels: the coordinates row, picture placeholders, thumbnail cards.
- **Charcoal Hover** (ink-3): hover fill for rows, tools and icon buttons; the resting fill of secondary pill buttons; scrollbar thumb and sheet grabber.
- **Cream** (cream): primary text on chrome; the board's inner rule; the toast's fill.
- **Cream Muted** (cream-2): secondary text, resting tool labels, placeholders, sub-lines.
- **Cream Faint** (cream-3): non-reading marks: the idle presence dot, the separator dot in the visitor pill, keycap hints, result icons. Never reading text.
- **Cream Hairline** (line): every chrome border and divider.
- **Map Ground** (map-ground): the canvas colour behind the map before tiles land.

### Named Rules
**The Colour By Role Rule.** Green is a place name, terracotta is pressed or primary, gold is here, live or focused. A colour never appears outside its role, and no new accent joins the five.

**The One Terracotta Rule.** A view has at most one primary pill button. Everything else is a secondary pill on Charcoal Hover or a quiet text button.

## Typography

**Tamil Display:** Baloo Thambi 2, self-hosted as "Tamil Display", weights 400 to 800, Tamil unicode-range only.
**Tamil Text:** Mukta Malar, self-hosted as "Tamil Text", 400 / 600 / 700, Tamil unicode-range only.
**Latin Text:** Hind Madurai, self-hosted as "Latin Text", 400 / 600 / 700, Latin unicode-range only.
**Pixel:** Silkscreen, self-hosted as "Pixel", 400 / 700, logotype only.

**Character:** Hind Madurai and Mukta Malar are drawn as a family, so English and Tamil share weight and colour on one line; Baloo Thambi 2's rounder, heavier Tamil gives the boards their painted-sign voice. Silkscreen ties the wordmark to the pixel art and goes nowhere else.

### The script split
The text stack lists Tamil Text first, then Latin Text; the sign stack lists Tamil Display first, then Latin Text. Because each face declares only its script's unicode-range, the browser draws Tamil characters from the Tamil face and everything else from Hind Madurai, inside the same element. The logotype's Tamil (சென்னை), dock title glosses and category glosses use the sign stack; everything else uses the text stack. Digits are lining throughout, tabular wherever numbers sit in columns or count (plates, pins, presence, coordinates). The two most-needed files (Latin 400, Tamil Display) are preloaded.

### Hierarchy
- **Logotype** (Pixel 400, 16px, line-height 1, letter-spacing 0, uppercase): "Isometric Chennai" in the top-left chip at every width, paired with the Tamil name in the sign stack at 17px 600 in gold (15px on phones).
- **Display** (Tamil Display 600, 20px, 1.25): the Tamil line of the signboard card.
- **Sign Label** (700, 13px, 1.2, 0.07em, uppercase): the English line under the Tamil on the signboard, as on the street boards.
- **Sign Caption** (Tamil Display 600, 12.5px, 1.3): the Tamil line of a thumbnail caption, above the English name at 12px 600 in cream.
- **Headline** (700, 17px, 1.2): dock titles, with a 13px gold Tamil gloss on its own line beneath.
- **Title** (600, 14.5px, 1.3): place names in the list; 600 at the body size in search rows; 12.5px on thumbnails.
- **Body Long** (400, 15px, 1.6): the place blurb. About paragraphs run at 14.5px, 1.6, capped at 62ch.
- **Body** (400, 14px, 1.45): the default; secondary lines at 13 to 13.5px in Cream Muted.
- **Group Heading** (700, 12px, 1.3, 0.08em, uppercase, Cream Muted): the heading of each places category and About section, followed by its Tamil gloss in the sign stack in Cream Muted, unspaced and not uppercased.
- **Label** (600, 10.5px, 1, 0.01em): tool labels under their icons.

### Named Rules
**The Script Split Rule.** Never pick a face per language by hand. Set the role's stack and let unicode-range choose; mark Tamil runs with lang="ta" for shaping and screen readers only.

**The Eight-Pixel Rule.** Silkscreen is set only at weight 400 and at multiples of 8px; anywhere else its pixel grid breaks.

**The Tamil First Rule.** Where a place name is shown as a board, Tamil sits above English. Everywhere else, Tamil sits beside or below English as a gloss of equal standing, never omitted.

## Layout

A fixed, full-viewport map with chrome docked to its edges at one gap (14px, 10px on phones). Clusters within an edge use an 8px gap.

- **Top left:** logotype chip, with the visitor pill stacked under it at every width. The visitor pill stays hidden until a real count arrives.
- **Top right:** search pill (300px wide, 52px tall) beside the labelled tool pill (52px tall). Search results drop 60px below as a 380px panel, capped at 460px or the viewport. When the places list opens, the map fits all places with extra room under the toolbar and beside the dock.
- **Left dock:** 360px wide, from 110px below the top to one gap above the bottom; header, scrolling body (14px 18px 20px padding), and a footer for previous and next place. While it is open, the bottom strip recentres in the remaining width.
- **Bottom centre:** the thumbnail strip, centred between the dock and the 228px navigator, up to 980px wide, scroll-snapped, with arrow buttons at each end.
- **Bottom right:** the OpenSeadragon navigator (200 by 148px), with the map credit chip above it.
- **Toast:** centred at the top, 78px down.

**At 1180px and below:** the search pill folds into a Search tool in the tool pill; while searching it drops below the toolbar (76px from the top, up to 380px wide) with results at 136px.

**At 1100px and below:** the navigator is removed, the strip takes its width, and the credit moves under the toolbar.

**At 960px and below:** tool labels hide and tools shrink to 42px.

**At 900px and below:** the Out and In tools hide.

The credit hides while searching at every width.

**At 720px and below:** the gap drops to 10px; the logotype and visitor pill stay stacked; the tool pill becomes a full-width bottom bar (58px plus the safe-area inset, top corners at 16px, labels shown again, zoom, full screen and collapse removed, the Search tool kept). Search becomes a full-width top pill shown only while searching (the logotype hides), results hang 64px below. The dock becomes a bottom sheet above the bar, up to 68vh, with 18px top corners and a 40 by 4px grabber; the strip sits above the bar with 124px thumbnails (70px pictures, captions at least 62px tall so the Tamil line can wrap to two lines) and no arrows, and hides while the sheet is open. The credit sits at the top right and hides while searching or while the sheet is open.

**The Clear Centre Rule.** Nothing but the toast and the map's own overlays occupies the middle of the viewport. When a place opens, the camera offsets so the place lands clear of the dock or the sheet.

## Elevation & Depth

Two layers only: the map, and chrome floating on it. Every floating surface takes the same soft two-layer lift and a cream hairline border; inside a panel, depth is tonal (Charcoal Raised insets, Charcoal Hover on interaction), never another shadow.

### Shadow Vocabulary
- **Lift** (`0 8px 24px rgba(10, 9, 8, .32), 0 1px 3px rgba(10, 9, 8, .38)`): every chip, pill, panel, the navigator, the toast and the search spot label.
- **Pin drop** (`0 3px 8px rgba(10, 9, 8, .4)`): map pin boards, so they read over the art.
- **Board drop** (`0 6px 16px rgba(10, 9, 8, .3)`): the signboard card only.
- **Live pulse** (gold ring from 0 to 7px, fading): the live-count dot and the search spot's landing dot.

**The Near-Opaque Rule.** Chrome is charcoal at 94% with no backdrop blur. It must read over any tile without tinting itself from the map beneath.

## Shapes

Rounded and soft, with radius stepping down as elements nest: pills (999px) for single-line controls (search, presence, pill buttons, toast, credit, ride HUD), 16px for the tool pill and multi-row panels (dock, results, strip), 12px for the logotype chip and tool buttons, 10px for rows, inner buttons, thumbnails, pictures, coordinates and the navigator, 8px for the signboard, 5px for number plates, pins, thumbnail captions and keycaps. The phone sheet and bottom bar round only their top corners (18px and 16px). Borders are 1px Cream Hairline; dividers inside panels use the same line. Icons are 20px stroke SVGs on a 24px grid at 1.75 stroke with round caps and joins, 16px inside pill buttons.

**The Inner Rule Rule.** The street-name board is defined by its inset cream rule (1.5px, 6px in on the signboard; 1px, 3px in on plates, pins and thumbnail captions), not by a border. Only boards carry it.

## Components

### Logotype chip
Charcoal chip with the Pixel wordmark in cream and சென்னை in gold beside it on a shared baseline; links back to the whole map.

### Visitor pill
A status pill (not a button) showing both counts at once: the live count "here now", a faint separator dot, then the total "visitors", bold figures in Indian digit grouping (1,23,456). The dot is Cream Faint while nobody is live and gold with a 2.4s pulse while anyone is. Hidden entirely when no count endpoint answers; counts are never invented.

### Search pill and results
Pill with a search icon, a 15px input and a "/" keycap that hides on focus (at 1180px and below it waits behind a Search tool); focus tints the border gold at 55%. Results are rows of an icon (road, pin, area, target) or a place's number plate, a bold title and a muted sub-line; hovered or keyboard-selected rows take Charcoal Hover, matched text is gold, and an empty state suggests what to type.

### Tool pill
Labelled icon buttons (icon over a 10.5px label) separated into groups by 1px hairlines: Places; Out, In, Full; AI art, Share, Ride, Report, About; collapse. Hover is Charcoal Hover; pressed is terracotta. Collapse hides all but itself and is remembered. A gold count badge can sit at a tool's top right.

### Street-name board (signature)
- **Signboard card header:** green board, 8px corners, cream inner rule, a cream number plate with the number in green, Tamil name in Tamil Display above the English name in spaced uppercase.
- **Number plate:** 24px green plate with a 1px cream inner rule and tabular figures; appears in the places list, search results and on thumbnails (20px there).
- **Thumbnail caption:** a small board under each strip picture, set 5px in from the card's edges: green, 5px corners, 1px cream inner rule, Tamil in Tamil Display above the English name.
- **Map pin:** the same plate on a 2px cream stem whose tip is the exact spot. Grows to 1.15 on hover or when its list row is hovered; the current place grows to 1.25 and turns gold with charcoal type and rule. Pins are always on the map. A greedy declutter runs on every viewport change and hides any pin whose box would overlap a more important one at the current zoom, in this order: the current place, heritage, coast and landmarks, neighbourhoods, then by number. Hidden pins return at a closer zoom.
- **Search spot:** for non-place hits, a charcoal label pill on a charcoal stem with a gold landing dot that pulses twice; it is a marker, not a board.

### Left dock
Panel with a header (title plus Tamil gloss, or an "All places" back button) and a close icon button, a scrolling body and, on cards, a footer naming the previous and next place. Three modes: places list grouped by category with numbered rows and an area column; place card (signboard, area and category line, an 8:5 picture cut from the map, blurb, a "draft text" note while unreviewed, coordinates inset with a Copy pill, and the primary Share pill); About (honest account of what is traced and what is painted, key list with keycaps, credits). Enters with a 16px slide and fade.

### Thumbnail strip
150 by 88px pictures cut from the map (124 by 70px on phones), each with its number plate at the top left and a street-board caption below; lifts 3px on hover; the current one carries a 2px gold inset ring and auto-scrolls to centre.

### Toast
Cream pill with charcoal text, slides down 8px and fades in for 1.8s ("Link copied", "Coordinates copied").

### Phone bottom bar and sheet
Described in Layout: the tool pill as a full-width bar with labels, and the dock as a bottom sheet with a grabber.

## Do's and Don'ts

### Do:
- **Do** set every named place as a street-name board (green, cream inner rule, Tamil above English) wherever it is the subject: pin, plate, thumbnail caption, signboard.
- **Do** keep map pins always on and let the priority declutter decide which ones show at a zoom; never stack overlapping boards.
- **Do** keep chrome at the edges at the shared gap, at 94% charcoal with the cream hairline and the Lift shadow.
- **Do** use the role stacks and let unicode-range split the scripts; give every English place name its Tamil.
- **Do** render the map and every picture cut from it with pixelated scaling.
- **Do** animate with the single ease-out curve (cubic-bezier(.16, 1, .3, 1)): 0.2s for hover and press, 0.25s for fades, 0.35s for panels and the strip; and keep the global reduced-motion switch that removes all animation and transition.
- **Do** hide a feature that has no real data (visitor counts, AI layer, ride) rather than showing placeholders or invented numbers.

### Don't:
- **Don't** use green for anything that is not a place name, or terracotta for anything that is not pressed or the one primary action.
- **Don't** add backdrop blur, translucent glass, or a dark map overlay; the map is shown as drawn.
- **Don't** use the Pixel face for anything but the logotype, or at any weight but 400 or any size that is not a multiple of 8px.
- **Don't** use hard offset (zero-blur) shadows anywhere; depth is Lift, Pin drop and Board drop only.
- **Don't** set reading text in Cream Faint; it is for dots, keycaps and icons.
- **Don't** place chrome in the centre of the map or add a second floating panel beside the dock.

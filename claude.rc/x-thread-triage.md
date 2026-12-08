# X launch thread: triage

Source: replies to [@rcdexta's launch post](https://x.com/rcdexta/status/2121765491790459245) (14 Nov 2026, 286K views, about 120 replies), read on 17 Nov 2026.

```
  ~120 replies
  ├── praise ............................. ~70%   (skip)
  ├── "make it for my city / open source?"  ~10   ← most asked, your call
  ├── feature ideas ....................... ~15   ← memory pins leads (4 people)
  ├── map faults + missing places ......... ~15   ← in flight
  └── troll ............................... 1     (skip)
```

## Status (17 Nov, 11 PM IST)

| # | What | Route | Status |
|---|---|---|---|
| 2 | Four new places: Velankanni Shrine, Kathipara Urban Square, Crocodile Bank, Adyar | [Crew ask #43](https://console.agent.cloud/apps/pixel-chennai/pipeline/43) | **Live** in v44. Places confirmed on the site; the search changes not checked by hand |
| 2 | Search forgives spelling, Gajendra Circle, "outside this map" for Tambaram and Vandalur | same | **Live** in v44 |
| 3.1 | Memory pins | [Crew ask #44](https://console.agent.cloud/apps/pixel-chennai/pipeline/44) | **Live** in v41. 3 memories shown so far |
| 1 | Kathipara surroundings look AI generated | Reported, self-repair | **No fault found.** Looked by eye: the flyover loops and the urban square read cleanly. Leave it |
| 1 | Elliot's Beach "not factually right" | Reported, self-repair | **No fault found.** The painting follows the map data; any mismatch is in the data, not the art |
| 1 | Chennai Central "tonsured" | Reply asking for a screenshot | Waiting on pixel-social's draft and their answer |
| 1 | "Site can't be reached" | agent.cloud issue #382 | Open: plain `http://` still answers 404 |
| 4 | Replies to the people who matter | `launch/social_handoff_x_thread.md` → pixel-social | Handed over 18 Nov; drafting |
| 4 | Open source or collaborators on agent.cloud | rc | Deciding |

**Self-repair, overall:** 9 of 24 reports repainted (was 1), 11 judged no fault, 4 left for a person (three "Wrong place" reports and one repeat). Checked by eye on the live map: the invented train viaduct, the canal seam and the beach asphalt are fixed. The beach one left a faint ghost of a tower at the patch edge.

## 1. Things wrong on the map

| What they said | Who | Route |
|---|---|---|
| "Kathipara urban square surroundings look very AI generated, fix that and it's perfect" (in Tamil) | @bennysilas_ | Reported, self-repair |
| "not factually right, check Elliot's beach" | @eyeofmind | Reported, self-repair |
| "why is legendary Chennai Central tonsured?" (17 likes, the most-liked complaint) | @logic | Needs a screenshot from them: our still of Central has its towers, so it's probably one zoom level or one tile |
| "one issue spotted" (screenshot near the Marina) | @suprava_saha | Ask them where |
| "Hulk on a tree" | @samrudha_surana | Funny artifact; leave it or report it |
| "This site can't be reached" screenshot (about 1K views) | @pranesh and one other | Plain `http://pixelchennai.com` still answers 404: agent.cloud's open issue #382 |

## 2. Missing places and search gaps

| Place | Painted? | What the ask does |
|---|---|---|
| Annai Velankanni Shrine (Besant Nagar), "the church near Ashtalakshmi temple" | Yes | New place with picture |
| Kathipara Urban Square | Yes | New place with picture |
| Madras Crocodile Bank | Yes | New place with picture |
| Adyar | Yes | New place (already a search area) |
| Gajendra Circle | Yes | New search entry |
| Conran Smith Road | Yes | OpenStreetMap spells it "Conron": search learns to forgive spelling |
| Gopalapuram | Yes | Already in search as an area |
| Tambaram, Vandalur Zoo | **No**, outside the painted map | Search says "Outside this map" |
| DakshinaChitra | Not found in OpenStreetMap | Left out for now |
| Coimbatore, Podanur | Another city | See "Other cities" below |

## 3. Feature ideas

| Idea | Who | Take |
|---|---|---|
| **Pin a memory or story to a spot** | @mister_mahajan, @vivekn, a Japanese reply, @sridharrajs | **In flight as #44** |
| Day, evening, night and "now" modes, moving metro | @MohapatraHemant (15 likes, the top suggestion) | Lovely, but a big art job |
| Restaurants, businesses, category-aware buildings | @wordsandforms, @aswinsamba | Map data, not art |
| Live weather, cyclone and flood alerts, flights, metro | @44dh1t (offers to build it) | Later |
| Turn it into a game | @Ayushmayank13, @ALENSANDEEP, @gvrayden | Not now |
| Civic proposals people can vote on | @AweOfExistence | Interesting, out of scope |
| "Maps with this font" | @suryakast | Smile |

## 4. Questions that deserve a reply

- **Open source, a playbook, other cities?** @coastaldemigod, @void0err (wants it in an Avadi community app, 3.9K views), @madhan_irl, @44dh1t, @AnirudhBala9, @ArunXplores, @santo4csk, Coimbatore twice. **Your decision.**
- **How was it made, by hand?** @shobin23, @kanimozhii_tvk (wants a video), @santo4csk, @eyeofmind (how blocks become buildings).
- **What did it cost to make and host?** @Spacefan2030, @dssagar93.
- **People who want to collaborate:** @MohapatraHemant (building a BLR version), @iVinay (The Madras Project, madras.v40.in, wants to compare notes), @44dh1t and @aramanujaa (DMs), @hariamogh (tinyhomes).
- **Amplification:** @TamilNaduInfra replied (2K views); @narayananh and @UpdatesChennai were tagged.

## 5. Noise

Pure praise, and one troll ("Chennai is the most boring tier 1 city").

## Still open for you

- Open source or a playbook: the most-asked question in the thread.
- Hand the replies in section 4 to the `pixel-social` agent to draft.

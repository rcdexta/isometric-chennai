# Notes for agents working on Pixel Chennai

This repository holds the map pipeline for pixelchennai.com: the plain isometric render (`render.py`), the painted art
layer (`ai_city.py`), and the helper scripts in `qa/`. The web app is a separate agent.cloud app. Its folder is
`~/agc-apps/pixel-chennai-ship`, and `web-app/` here is only the copy that the local preview reads.

## Art archive on R2

Old art that the live map no longer uses is not on this disk. It is in a private R2 bucket.

- Bucket: `pixelchennai-archive`, on the personal Cloudflare account. It has no public address.
- Moved on 22 Nov 2026, after release 59. Every object was checked against the local file by MD5 and size before the
  local file was deleted. 4,655 files, 66.4 GB.
- The script is `qa/archive_r2.py` (`list`, `upload`, `status`, `delete`). Its manifest and log are in
  `launch/ship_1122/archive/`.
- Moved again on 3 Dec 2026: the chosen paintings and the painter's inputs. The disk was 99% full. Same checks, same
  script (`ARCHIVE_BATCH=1203`). 18,245 files, 65.4 GB. Its manifest, log and `links.json` are in `launch/archive_1203/`.

An object key is the date, then the group, then the path the file had in this repository.

| Group | Key prefix | Size | What it holds |
|---|---|---|---|
| Chosen paintings | `2026-12-03/raw_chosen/` | 54.6 GB | The chosen painting of every tile except Chennai Central, from `ai_run_x6m/outs`, `ai_run_x6f/outs` and `ai_run_x6/outs`. The master art in the `out_ai_x6*` folders was stitched from them. |
| Painter inputs | `2026-12-03/inputs/` | 10.7 GB | The crops sent to the painter (`ai_run_x6*/inputs`) and the batch result sheets (`ai_run_x6m/results`). The inputs of one run linked to another run's. `links.json` lists those links, which were removed with the files. |
| Notes, 3 Dec | `2026-12-03/notes/` | 0.1 GB | The `state.json` of each run as it was that day, and `launch/archive_1203/links.json`. |
| Raw paintings no tile uses | `2026-11-22/raw_unused/` | 31.7 GB | Tries that were rejected or lost to a better try, from `ai_run_x6m/outs`, `ai_run_x6f/outs` and `ai_run_x6/outs`. File names are `<tile>_t<try>.png`. |
| Replaced master art | `2026-11-22/master_replaced/` | 23.6 GB | Full-quality art chunks as they were before the flyover, metro, airport and expansion repaints, from `out_ai_x6`, `out_ai_x6f`, `out_ai_x6m` and `out_ai_x6t`. |
| First map | `2026-11-22/first_map/out_ai/` | 11.0 GB | The art master of the first, smaller map (9 Nov 2026). |
| Notes | `2026-11-22/notes/` | 0.1 GB | The `state.json` of each run as it was that day, and `out_ai_x6/meta.json`. A state file says which tile, wave and check result each raw painting belongs to. |

What stays on disk after both moves:

- every try and every input of tiles `135_98` and `135_99` (Chennai Central), because a decision about them is open
- every chunk that the current art view `ai_x6t_view` links to (the master art), and the plain render that `base_x6ta_view`
  links to (`out_x6m`, `out_x6t0`, `out_x6t`)
- the training pairs (`ai_run_x6/lora_pairs`, `ai_run_x6/chennai_pairs`, `ai_run_x6m/pairs`, `ai_run_x6f/pairs`)

To paint a tile again, `ai_city.py` makes its input afresh. Fetch a chosen painting back only to redo a stitch.

### How to get a file back

The store keys in `.env` reach only the public tile bucket `pixelchennai`. For the archive, use the Cloudflare CLI from
this folder, which is bound to the personal profile. Make sure of that with `cf auth whoami` first.

```sh
# list one group (1,000 objects a call at most: narrow the prefix to see more)
cf r2 objects list --bucket-name pixelchennai-archive --prefix 2026-11-22/master_replaced/out_ai_x6/chunks/ --per-page 1000

# fetch one file (the command writes the bytes to standard output)
cf r2 objects get 2026-11-22/master_replaced/out_ai_x6/chunks/131_90.png --bucket-name pixelchennai-archive > /tmp/131_90.png
```

Do not put a fetched chunk back into `out_ai_x6/chunks` under its old name without a reason: the current view links to
the newer chunk in another folder, so the old one is only for reference.

## Publishing tiles

Read the project memory first (`isometric-chennai-pipeline`). Three rules cost real faults on 22 Nov 2026:

1. A tile of the art layer keeps its transparency. A tool that opens one as RGB and saves it turns the map's soft edge
   into solid black at whole-map zoom.
2. A parent tile of the plain layer fills a missing child with the page's charcoal, `#201e1c`, never with the render's
   cream. `qa/expand/reparent.py` repairs a pyramid that got this wrong.
3. Look at the whole-map view in a browser before and after a publish, not only at street zoom.

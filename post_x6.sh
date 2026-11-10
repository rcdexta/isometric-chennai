#!/bin/sh
# After `ai_city.py run` on the south-west map: fix clashing and below-bar tiles, stitch, fade the edge, tile, rebuild the viewer data.
# Spend stays under AI_CAP_USD (the redo stops itself at the cap).
set -eu
cd "$(dirname "$0")"
export AI_BASE=out_x6w AI_RUN=ai_run_x6 AI_OUT=out_ai_x6 AI_DATA=data_x6 AI_CORE=data_x/region.geojson AI_CAP_USD=800
PY=.venv/bin/python
$PY ai_city.py clashes
$PY ai_city.py redo
rm -rf ai_run_x6/masks                      # pilot seams were cut before their neighbours existed
$PY ai_city.py stitch
$PY edge_x.py out_ai_x6 out_ai_x6e data_x6 data_x/region.geojson 201e1c
$PY tile.py --src out_ai_x6e --name chennai_ai_x6 --ext webp --dst out/tiles --preview out_ai_x6e/preview.png --alpha
rm -rf out/places_x6
$PY viewer_data.py x6
echo "post-run done"

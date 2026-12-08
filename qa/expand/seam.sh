#!/bin/zsh
# The seam round (22 Nov 2026): stitch the new tiles again, even the open ground across tile borders (ground.py) before the
# regrade, lay the result into the art, and cut the art tiles. Nothing paid, no network but cut.py's reads of live tiles.
# usage: qa/expand/seam.sh [KEYS.json=qa/expand/seam_keys.json] [MIN_WAVE=106]
cd /Users/rc/isometric-chennai; KEYS=${1:-qa/expand/seam_keys.json}; W=${2:-106}; RAW=out_ai_x6t_stitch; G=out_ai_x6t_ground
rm -rf $G $RAW/chunks
STITCH_ONLY=1 SAMPLE=1 qa/expand/stitch.sh $KEYS $W || exit 1
AI_BASE=out_x6t AI_RUN=ai_run_x6m AI_DATA=data_x6t PYTHONPATH=. .venv/bin/python qa/expand/ground.py $RAW $G $KEYS || exit 1
( export AI_BASE=out_x6t AI_RUN=ai_run_x6t_stitch AI_OUT=$G AI_DATA=data_x6t AI_CORE=data_x6t/region.geojson AI_FEATHER_POW=6 AI_SEA_ON_WATER=1 AI_TWO_BAND=24 \
         AI_LEVEL=1 AI_STALE=1 AI_SEA_RING=1 AI_PLAIN_WATER=1 AI_GROUND=1 AI_CHUNKS=ai_run_x6t_stitch/chunks.txt AI_WATER_ALL=1
  .venv/bin/python ai_city.py regrade ) || exit 1
PATCH_MASTER=ai_x6t_view PYTHONPATH=. .venv/bin/python qa/expand/patch.py $G out_ai_x6p $KEYS $W || exit 1
rm -rf $G $RAW/chunks                                   # 12 GB of working chunks: the result is in out_ai_x6p
.venv/bin/python qa/expand/cut.py ai || exit 1
echo "seam round exit 0"

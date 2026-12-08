#!/bin/zsh
# A working copy of the painting run: its own state.json, log, new inputs, new outs and masks; everything old is linked, so
# ai_run_x6 is only ever read. usage: make_run_copy.sh NAME     (for example ai_run_x6f)
cd /Users/rc/isometric-chennai
D=$1; [ -e $D/state.json ] && { echo "$D already has a state.json; not touching it"; exit 1; }
mkdir -p $D/inputs $D/outs $D/masks && cp ai_run_x6/state.json $D/state.json
R=$PWD/ai_run_x6
for sub in inputs masks; do for f in $R/$sub/*(N); do ln -s $f $D/$sub/${f:t}; done; done
for f in style_ref.png sea_seamless.png refs; do ln -s $R/$f $D/$f; done
echo "$D ready: $(ls $D/inputs | wc -l) inputs and $(ls $D/masks | wc -l) masks linked"

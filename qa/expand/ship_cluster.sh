#!/bin/zsh
# Publish a small repaint's art tiles under the live names. Levels MIN to 20 of out/tiles/<DIR> go to the live art pyramid.
# The page must then name the redraw (data-redrawn) for visitors to fetch them again.
# usage (repo root): qa/expand/ship_cluster.sh DIR [MIN_LEVEL=10]
set -eu; cd "$(dirname "$0")/../.."
B=pixelchennai; ACCOUNT=9b3a4637d156db40bd85c878181819ec; E="https://$ACCOUNT.r2.cloudflarestorage.com"
set -a; . ./.env; set +a
export AWS_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY" AWS_DEFAULT_REGION=auto AWS_REGION=auto
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
CC='public, max-age=31536000, immutable'; D=$1; MIN=${2:-10}; n=0
for l in $(seq $MIN 20); do
  [[ -d out/tiles/$D/$l ]] || continue
  s5cmd --endpoint-url "$E" --numworkers 32 --retry-count 20 --log error cp --content-type image/webp --cache-control "$CC" "out/tiles/$D/$l/*.webp" "s3://$B/tiles/chennai_ai_x6_files/$l/"
  n=$((n + $(ls out/tiles/$D/$l | wc -l)))
done
echo "$n tiles of $D uploaded to chennai_ai_x6_files, levels $MIN to 20, $(date +%H:%M:%S)"

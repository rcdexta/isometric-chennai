#!/bin/zsh
# Publish the changed tiles under the live names: the plain layer first, then the art. Tiles keep their names, so the page
# must name the redraw (data-redrawn) for visitors to fetch them again. Run with the repair worker paused.
# usage (repo root): qa/expand/ship_tiles.sh [plain|art|both]
set -eu; cd "$(dirname "$0")/../.."
B=pixelchennai; ACCOUNT=9b3a4637d156db40bd85c878181819ec; E="https://$ACCOUNT.r2.cloudflarestorage.com"
set -a; . ./.env; set +a
export AWS_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY" AWS_DEFAULT_REGION=auto AWS_REGION=auto
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
CC='public, max-age=31536000, immutable'; W=${1:-both}
up() { s5cmd --endpoint-url "$E" --numworkers 48 --retry-count 20 --log error cp --exclude '*.json' --exclude '.DS_Store' --content-type image/webp --cache-control "$CC" "out/tiles/$1/*" "s3://$B/tiles/$2/"; echo "$1 -> $2 uploaded $(date +%H:%M)"; }
[[ $W == plain || $W == both ]] && up chennai_x6t_files chennai_x6b_files
[[ $W == art || $W == both ]] && up chennai_ai_x6t_files chennai_ai_x6_files
echo "tiles done"

#!/bin/sh
# Upload the site in out/ to R2 over its S3 API, with cache headers on every object.
# usage: ./deploy_r2.sh [tiles] [BUCKET]    needs R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY in .env
#   pages and viewer data always go up; "tiles" first syncs the Greater Chennai pyramids (~350k objects, immutable) with s5cmd
# Tile names are cached for a year, so a re-rendered map must get new pyramid names, never overwrite these.
set -eu
cd "$(dirname "$0")"
TILES=0; [ "${1:-}" = tiles ] && { TILES=1; shift; }
B=${1:-pixelchennai}; ACCOUNT=9b3a4637d156db40bd85c878181819ec
set -a; . ./.env; set +a
export AWS_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY" AWS_DEFAULT_REGION=auto AWS_REGION=auto
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
export AWS_CONFIG_FILE="$(mktemp)"; printf '[default]\ns3 =\n  max_concurrent_requests = 64\n' > "$AWS_CONFIG_FILE"
S3="aws s3 --endpoint-url https://$ACCOUNT.r2.cloudflarestorage.com --only-show-errors"
CC='public, max-age=31536000, immutable'; SHORT='public, max-age=300'
put() { $S3 cp "out/$1" "s3://$B/${3:-$1}" --content-type "$2" --cache-control "$SHORT"; }

# tiles before pages, so the home page never points at pyramids that are not there yet
if [ "$TILES" = 1 ]; then
  for n in chennai_x5 chennai_ai_x5; do
    $S3 cp "out/tiles/$n.dzi" "s3://$B/tiles/$n.dzi" --content-type application/xml --cache-control "$CC"
    s5cmd --endpoint-url "https://$ACCOUNT.r2.cloudflarestorage.com" --log error sync --size-only \
      --content-type image/webp --cache-control "$CC" "out/tiles/${n}_files/" "s3://$B/tiles/${n}_files/"   # skips what is already up
    echo "tiles $n uploaded"
  done
fi

HTML='text/html; charset=utf-8'; JS='text/javascript; charset=utf-8'
for f in viewer.js ride.js report.js; do put $f "$JS"; done
put viewer.css 'text/css; charset=utf-8'; put fonts/fonts.css 'text/css; charset=utf-8'
$S3 cp out/fonts "s3://$B/fonts" --recursive --exclude '*' --include '*.woff2' --content-type font/woff2 --cache-control 'public, max-age=604800'
for f in viewer_x.json search_x.json meta_x.json meta.json ride_mount_road_x.json ride_mount_road.json fps/mount_road.json; do put $f application/json; done
put minimap_x.webp image/webp
$S3 cp out/places "s3://$B/places" --recursive --exclude '*.json' --content-type image/webp --cache-control "$SHORT"
put fps.html "$HTML"
put index.html "$HTML" classic.html          # the original core-city viewer (chennai_v3 tiles, already on R2)
put x.html "$HTML"
put x.html "$HTML" index.html                # the Greater Chennai viewer is the home page; last, once everything it needs is up
echo "uploaded to $B"

#!/bin/sh
# Upload the viewer and tile pyramids in out/ to R2 over its S3 API, with cache headers on every object.
# usage: ./deploy_r2.sh [BUCKET]    needs R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY in .env
set -eu
cd "$(dirname "$0")"
B=${1:-pixelchennai}; ACCOUNT=9b3a4637d156db40bd85c878181819ec
set -a; . ./.env; set +a
export AWS_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID" AWS_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY" AWS_DEFAULT_REGION=auto
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
export AWS_CONFIG_FILE="$(mktemp)"; printf '[default]\ns3 =\n  max_concurrent_requests = 64\n' > "$AWS_CONFIG_FILE"
S3="aws s3 --endpoint-url https://$ACCOUNT.r2.cloudflarestorage.com --only-show-errors"
CC='public, max-age=31536000, immutable'
$S3 cp out/index.html "s3://$B/index.html" --content-type 'text/html; charset=utf-8' --cache-control 'public, max-age=300'
$S3 cp out/meta.json "s3://$B/meta.json" --content-type application/json --cache-control 'public, max-age=300'
for n in chennai_v3 chennai_ai_v3; do
  $S3 cp "out/tiles/$n.dzi" "s3://$B/tiles/$n.dzi" --content-type application/xml --cache-control "$CC"
done
$S3 cp out/tiles/chennai_v3_files "s3://$B/tiles/chennai_v3_files" --recursive --content-type image/png --cache-control "$CC"
$S3 cp out/tiles/chennai_ai_v3_files "s3://$B/tiles/chennai_ai_v3_files" --recursive --content-type image/webp --cache-control "$CC"
echo "uploaded to $B"

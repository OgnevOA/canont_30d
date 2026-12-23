#!/bin/bash
# Three shots through colour filters, mixed into one colour photo.
# usage: tools/color_shot.sh [photo.png]     (keep the camera still)
set -e
out=${1:-color_$(date +%Y%m%d_%H%M%S).png}
tools=$(dirname "$0")
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT

for shot in red green blue; do
    read -rp "Put the ${shot^^} filter on, then press Enter "
    # The same speeds for all three, so the colours keep their balance
    python3 "$tools/raw.py" "$dir/$shot.json" \
        48000:2 24000:2 12000:2 6000:3 3000:3 1500:4 750:10 400:40 lens
done

python3 "$tools/color_mix.py" "$dir"/{red,green,blue}.json "$out"
echo "Saved $out"

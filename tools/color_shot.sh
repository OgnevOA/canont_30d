#!/bin/bash
# Four shots through colour filters, stitched into one colour photo.
# usage: tools/color_shot.sh [photo.png]     (camera in live view, keep it still)
set -e
out=${1:-color_$(date +%Y%m%d_%H%M%S).png}
port=${PORT:-/dev/ttyUSB0}
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT

for shot in red green blue no; do
    read -rp "Put the camera on: ${shot^^} filter, then press Enter "
    sleep 2     # let the auto shutter settle
    python3 "$(dirname "$0")/devctl.py" "$port" "$dir" "S=$shot"
    # The picture's own 30x27 pixels, without the meter strip under it
    magick "$dir/$shot.png" -crop 240x216+0+0 +repage -define sample:offset=0 -sample 30x27! \
        -colorspace gray -contrast-stretch 0.5%x0.5% "$dir/$shot.png"
done

# How much of each shot goes into red, green and blue (from the colour card)
mix() { magick "$dir"/{red,green,blue,no}.png -poly "$1,1 $2,1 $3,1 $4,1" "$dir/$5.png"; }
mix  2.98 -2.25 -0.42 0.69  R
mix -1.07  0.36 -0.41 2.12  G
mix -1.94  0.55  0.77 1.62  B
magick "$dir"/{R,G,B}.png -combine -set colorspace sRGB -sample 1600% "$out"
echo "Saved $out"

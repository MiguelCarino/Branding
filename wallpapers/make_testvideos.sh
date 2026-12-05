#!/usr/bin/env bash
# make_testvideos.sh: video tests built from the test cards (make_testcards.py).
#
#   make_testvideos.sh transcode [WxH]   each card through every encoder ffmpeg has here,
#                                        decoded again and scored (PSNR, SSIM) against the PNG
#   make_testvideos.sh interpolate       a 60 fps pan over the motion card (the ground truth),
#                                        the same at 30 fps, ffmpeg's own interpolation back to 60,
#                                        and its score against the truth
#   make_testvideos.sh scale             the sharpness card resized with each ffmpeg scaler,
#                                        down from 3840x2160 and up from 1920x1080
#   make_testvideos.sh compare A B       PSNR and SSIM of any video against a reference
#                                        (e.g. your own interpolator's 60 fps against the truth)
#   make_testvideos.sh all               transcode, interpolate and scale
#
# Writes to out/testcards/video/ (not committed: build it where you test).
# Needs ffmpeg: Fedora `sudo dnf install ffmpeg-free`, Mac `brew install ffmpeg`,
# Debian/Ubuntu `sudo apt install ffmpeg`. Runs on macOS's bash 3.2.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
CARDS="$HERE/out/testcards"
VIDEO="$CARDS/video"
FF=(ffmpeg -nostdin -hide_banner -loglevel error -y)
export SVT_LOG=1    # SVT-AV1 prints its banner at any ffmpeg log level

die() { echo "make_testvideos.sh: $*" >&2; exit 1; }
command -v ffmpeg >/dev/null || die "ffmpeg is not installed (see the top of this script)"

card() {  # card <WxH> <name> -> path, or fail
  local p="$CARDS/$1/carino-test-$2.png"
  [ -f "$p" ] || die "no $p: run make_testcards.py --size $1 first"
  echo "$p"
}

ENCODER_LIST=$(ffmpeg -hide_banner -encoders 2>/dev/null || true)
has_encoder() { case "$ENCODER_LIST" in *" $1 "*) return 0 ;; *) return 1 ;; esac; }

# The scores, from ffmpeg's summary lines only.
summary() {
  local a=$1 b=$2 b_in=(-i "$2")
  case "$b" in *.png) b_in=(-loop 1 -i "$b") ;; esac
  ffmpeg -nostdin -hide_banner -nostats -i "$a" "${b_in[@]}" -filter_complex \
    "[0:v]format=gbrp,split[a1][a2];[1:v]format=gbrp,split[b1][b2];[a1][b1]psnr=shortest=1;[a2][b2]ssim=shortest=1" \
    -f null - 2>&1 | grep -E 'PSNR|SSIM' | sed -E 's/^\[Parsed_[a-z]+_[0-9]+ @ [^]]+\] //'
}

# Encoders and their settings: name, codec, extension, options
ENCODERS="libx264|mp4|-crf 23 -preset medium
libx265|mp4|-crf 28 -preset medium -tag:v hvc1
libsvtav1|mkv|-crf 35 -preset 8
libaom-av1|mkv|-crf 35 -cpu-used 8 -row-mt 1
libvpx-vp9|webm|-crf 33 -b:v 0 -row-mt 1 -deadline good -cpu-used 4
libopenh264|mp4|-b:v 8M"

transcode() {
  local size=${1:-1920x1080} out="$VIDEO/transcode/${1:-1920x1080}" name src line enc ext opts f
  mkdir -p "$out"
  for name in 01-calibration 02-ramps 03-radiology-qc 04-sharpness 05-chroma 06-color 07-motion; do
    src=$(card "$size" "$name")
    echo "== $name"
    while IFS= read -r line; do
      enc=${line%%|*}; line=${line#*|}; ext=${line%%|*}; opts=${line#*|}
      has_encoder "$enc" || { echo "   $enc: not in this ffmpeg, skipped"; continue; }
      f="$out/$name.$enc.$ext"
      # 2 s at 30 fps; BT.709 limited range 4:2:0, the way almost all video is delivered
      # shellcheck disable=SC2086
      "${FF[@]}" -loop 1 -framerate 30 -t 2 -i "$src" \
        -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" \
        -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
        -c:v "$enc" $opts "$f"
      "${FF[@]}" -i "$f" -vf "scale=in_color_matrix=bt709:in_range=tv,format=rgb24" -frames:v 1 "${f%.*}.png"
      printf '   %-12s %8s  ' "$enc" "$(du -h "$f" | cut -f1)"
      summary "${f%.*}.png" "$src" | sed -nE 's/.*All:([0-9.]+).*/SSIM \1/p; s/.*average:([0-9.inf]+).*/PSNR \1 dB/p' \
        | tr '\n' ' '
      echo
    done <<EOF
$ENCODERS
EOF
  done
  echo "Decoded first frames are next to each file ($out): compare them with the cards by eye too."
}

interpolate() {
  local src out="$VIDEO/interpolate"
  src=$(card 3840x2160 07-motion)
  mkdir -p "$out"
  # The truth: a 1920x1080 window gliding over the 3840x2160 card, 4 px right and 1 px down per frame
  "${FF[@]}" -loop 1 -framerate 60 -t 6 -i "$src" \
    -vf "crop=1920:1080:x='n*4':y='n',format=yuv444p" -c:v ffv1 -level 3 "$out/truth-60fps.mkv"
  # What an interpolator gets: every other frame
  "${FF[@]}" -i "$out/truth-60fps.mkv" -vf "select='not(mod(n,2))',setpts=N/30/TB" -r 30 \
    -c:v ffv1 -level 3 "$out/input-30fps.mkv"
  # ffmpeg's own motion-compensated interpolation, as a baseline to beat
  "${FF[@]}" -i "$out/input-30fps.mkv" -vf "minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir" \
    -c:v ffv1 -level 3 "$out/minterpolate-60fps.mkv"
  echo "Truth: $out/truth-60fps.mkv   input: $out/input-30fps.mkv"
  echo "minterpolate against the truth:"
  summary "$out/minterpolate-60fps.mkv" "$out/truth-60fps.mkv"
  echo "Score your own: make_testvideos.sh compare <your 60 fps file> $out/truth-60fps.mkv"
}

scale() {
  local big small out="$VIDEO/scale" f
  big=$(card 3840x2160 04-sharpness)
  small=$(card 1920x1080 04-sharpness)
  mkdir -p "$out"
  for f in neighbor bilinear bicubic lanczos spline; do
    "${FF[@]}" -i "$big" -vf "scale=1280:720:flags=$f+accurate_rnd+full_chroma_int" "$out/down-3840-to-1280.$f.png"
    "${FF[@]}" -i "$small" -vf "scale=3840:2160:flags=$f+accurate_rnd+full_chroma_int" "$out/up-1920-to-3840.$f.png"
  done
  echo "Resized cards in $out: look at the zone plate's rings (aliasing) and the multiburst (blur)."
}

case "${1:-}" in
  transcode) transcode "${2:-1920x1080}" ;;
  interpolate) interpolate ;;
  scale) scale ;;
  compare) [ $# -eq 3 ] || die "compare needs two files"; summary "$2" "$3" ;;
  all) transcode "${2:-1920x1080}"; interpolate; scale ;;
  *) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac

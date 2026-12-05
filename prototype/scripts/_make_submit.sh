#!/usr/bin/env bash
set -euo pipefail
DEST="/mnt/c/Users/vs/OneDrive/Documents/Default Project/SUBMIT_codenrock"
SRC="/home/vs/SCIENCE/Business/tb/prototype/docs"
mkdir -p "$DEST/02_prezentaciya/alternativ_10_slide"
cp "$SRC/radar_emitenta_final.pptx" "$DEST/02_prezentaciya/radar_emitenta_final.pptx"
cp "$SRC/radar_emitenta_final.pdf"  "$DEST/02_prezentaciya/radar_emitenta_final.pdf"
cp "$SRC/radar_emitenta_demo.pptx"  "$DEST/02_prezentaciya/alternativ_10_slide/radar_emitenta_demo_10_slide.pptx"
echo "=== 02_prezentaciya ==="
ls -la "$DEST/02_prezentaciya"
echo "=== alternativ_10_slide ==="
ls -la "$DEST/02_prezentaciya/alternativ_10_slide"

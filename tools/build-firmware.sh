#!/usr/bin/env bash
# Compiles the sketch: tools/build-firmware.sh [esp8266|esp32]
# Without a board it builds both and writes what the browser installer needs to site/firmware/.
# The cores and libraries come from .github/setup-arduino.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p site/firmware

build() {
  local fqbn=esp32:esp32:esp32 result=merged.bin
  if [ "$1" = esp8266 ]; then fqbn=esp8266:esp8266:nodemcuv2 result=bin; fi
  # Each board needs its own folder, or two builds at the same time destroy each other.
  arduino-cli compile --fqbn "$fqbn" --build-path "build/$1" claude_usage_display
  cp "build/$1/claude_usage_display.ino.$result" "site/firmware/$1.bin"
}

if [ $# -gt 0 ]; then
  build "$1"
  exit
fi
build esp8266 & first=$!
build esp32
wait "$first"
version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' usage_display.py)
cat > site/firmware/manifest.json <<JSON
{
  "name": "Claude Usage Display",
  "version": "$version",
  "new_install_prompt_erase": true,
  "builds": [
    { "chipFamily": "ESP8266", "parts": [{ "path": "esp8266.bin", "offset": 0 }] },
    { "chipFamily": "ESP32", "parts": [{ "path": "esp32.bin", "offset": 0 }] }
  ]
}
JSON

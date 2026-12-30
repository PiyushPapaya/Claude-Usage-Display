#!/usr/bin/env bash
# The versions the firmware is built with: .github/setup-arduino.sh [esp8266|esp32]
set -euo pipefail
export ARDUINO_BOARD_MANAGER_ADDITIONAL_URLS="https://arduino.esp8266.com/stable/package_esp8266com_index.json https://espressif.github.io/arduino-esp32/package_esp32_index.json"
arduino-cli core update-index
if [ "${1:-esp8266}" = esp8266 ]; then arduino-cli core install esp8266:esp8266@3.1.2; fi
if [ "${1:-esp32}" = esp32 ]; then arduino-cli core install esp32:esp32@4.0.0; fi
arduino-cli lib install U8g2@2.36.19 ArduinoJson@7.4.3 WiFiManager@2.0.17

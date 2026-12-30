// Claude Usage Display for ESP8266 and ESP32 with a 128x64 I2C OLED (SH1106 or SSD1306).
//
// Asks usage_display.py on your computer for the numbers and shows them. What the pages look
// like is in screen.cpp. There is nothing to fill in here: WiFi and the pairing code are entered
// on a phone, and the computer is found by a broadcast in the local network.

#ifdef ESP32
  #include <HTTPClient.h>
  #include <WiFi.h>
  static const int PIN_SDA = 21, PIN_SCL = 22;
  #define BUTTON_NAME "BOOT"
#else
  #include <ESP8266HTTPClient.h>
  #include <ESP8266WiFi.h>
  static const int PIN_SDA = 4, PIN_SCL = 5;  // D2, D1
  #define BUTTON_NAME "FLASH"
#endif
#include <ArduinoJson.h>
#include <EEPROM.h>
#include <U8g2lib.h>
#include <WiFiManager.h>
#include <WiFiUdp.h>
#include <Wire.h>

#include "screen.h"

static const int PIN_BUTTON = 0;  // FLASH on the NodeMCU, BOOT on ESP32 boards.
static const uint16_t PORT = 8377;
static const char* const SETUP_NAME = "usage-display";
static const unsigned long POLL_MS = 10000, FIND_MS = 3000, HOLD_MS = 3000;

struct Settings {
  uint32_t magic;
  char code[16];
  char address[40];  // Empty: look for the computer.
  bool ssd1306;
} settings;
static const uint32_t MAGIC = 0x43554432;

// Both controllers use the same buffer, so the choice can wait until the board runs.
class Display : public U8G2 {
 public:
  void begin(bool ssd1306) {
    auto setup = ssd1306 ? u8g2_Setup_ssd1306_i2c_128x64_noname_f : u8g2_Setup_sh1106_i2c_128x64_noname_f;
    setup(&u8g2, U8G2_R0, u8x8_byte_arduino_hw_i2c, u8x8_gpio_and_delay_arduino);
    u8x8_SetPin_HW_I2C(getU8x8(), U8X8_PIN_NONE, PIN_SCL, PIN_SDA);
    U8G2::begin();
  }
} display;

Screen screen;
WiFiUDP udp;
IPAddress computer;
bool found = false;
int failures = 0;
unsigned long lastPoll = 0, lastFind = 0, pressedSince = 0;

void show() {
  static int brightness = -1;
  const int wanted = draw(screen, display.getBufferPtr(), millis());
  if (wanted != brightness) display.setContrast(brightness = wanted);
  display.sendBuffer();
}

void message(const char* title, const char* a = "", const char* b = "", const char* c = "") {
  strlcpy(screen.title, title, sizeof(screen.title));
  strlcpy(screen.lines[0], a, sizeof(screen.lines[0]));
  strlcpy(screen.lines[1], b, sizeof(screen.lines[1]));
  strlcpy(screen.lines[2], c, sizeof(screen.lines[2]));
}

// ---------------------------------------------------------------- setup on a phone

void openSetup(bool always) {
  char password[9], line[24];
  snprintf(password, sizeof(password), "%08ld", random(100000000));
  snprintf(line, sizeof(line), "Password: %s", password);
  message("Setup", "WiFi: usage-display", line, "Open 192.168.4.1");

  WiFiManager portal;
  WiFiManagerParameter code("code", "Pairing code from your computer", settings.code, sizeof(settings.code) - 1);
  WiFiManagerParameter address("address", "Address of the computer (empty: find it)", settings.address,
                               sizeof(settings.address) - 1);
  WiFiManagerParameter panel("ssd1306", "The picture is shifted (SSD1306 display)", "T", 2,
                             settings.ssd1306 ? "type=\"checkbox\" checked" : "type=\"checkbox\"", WFM_LABEL_AFTER);
  portal.addParameter(&code);
  portal.addParameter(&address);
  portal.addParameter(&panel);
  bool saved = false;
  portal.setSaveConfigCallback([&]() { saved = true; });
  portal.setSaveParamsCallback([&]() { saved = true; });
  portal.setBreakAfterConfig(true);  // Keep the code even if the WiFi password was wrong.
  portal.setAPCallback([](WiFiManager*) { show(); });
  portal.setConfigPortalTimeout(300);

  const bool connected = always ? portal.startConfigPortal(SETUP_NAME, password)
                                : portal.autoConnect(SETUP_NAME, password);
  if (saved) {
    settings.magic = MAGIC;
    strlcpy(settings.code, code.getValue(), sizeof(settings.code));
    strlcpy(settings.address, address.getValue(), sizeof(settings.address));
    settings.ssd1306 = panel.getValue()[0] == 'T';
    EEPROM.put(0, settings);
    EEPROM.commit();
  }
  if (saved || always || !connected) ESP.restart();
}

// ---------------------------------------------------------------- the computer

// The answer to our broadcast tells us where the computer is, also after its address has changed.
void findComputer() {
  if (settings.address[0]) {
    found = computer.fromString(settings.address) || WiFi.hostByName(settings.address, computer) == 1;
    return;
  }
  char answer[32];
  while (udp.parsePacket() > 0) {
    const int n = udp.read(answer, sizeof(answer) - 1);
    answer[n > 0 ? n : 0] = 0;
    if (strncmp(answer, "usage-display ", 14) != 0) continue;
    computer = udp.remoteIP();
    found = true;
    return;
  }
  if (lastFind && millis() - lastFind < FIND_MS) return;
  lastFind = millis();
  udp.beginPacket(IPAddress(255, 255, 255, 255), PORT);
  udp.print("usage-display?");
  udp.endPacket();
}

void readLimit(JsonObject from, Limit& to) {
  to.pct = from["pct"] | -1;
  to.resetsIn = from["resets_in"] | 0;
  to.projected = from["projected"] | -1;
  for (int i = 0; i < TREND_POINTS; i++) to.trend[i] = from["trend"][i] | -1;
}

void fetchNumbers() {
  WiFiClient client;
  HTTPClient http;
  http.setTimeout(2000);
  http.begin(client, "http://" + computer.toString() + ":" + PORT + "/usage");
  http.addHeader("X-Pairing-Code", settings.code);
  const int status = http.GET();
  JsonDocument data;
  const bool ok = status == 200 && !deserializeJson(data, http.getString()) && data["v"] == 2;
  http.end();

  if (status == 401 || status == 429) {
    message("Wrong code", "Hold " BUTTON_NAME " for 3 s", "to enter the code", "from your computer");
    return;
  }
  if (!ok) {
    if (++failures < 2) return;
    screen.offline = 1;
    found = false;
    return;
  }
  failures = 0;
  readLimit(data["five_hour"], screen.limit[SESSION]);
  readLimit(data["seven_day"], screen.limit[WEEK]);
  screen.age = data["age"] | 0;
  screen.minute = data["minute"] | 720;
  screen.receivedMs = millis();
  screen.offline = 0;
  message("");
}

// ----------------------------------------------------------------

void setup() {
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  EEPROM.begin(sizeof(Settings));
  EEPROM.get(0, settings);
  if (settings.magic != MAGIC) settings = Settings();
  settings.code[sizeof(settings.code) - 1] = 0;
  settings.address[sizeof(settings.address) - 1] = 0;

  display.begin(settings.ssd1306);
  display.setBusClock(400000);
  message("Hello", "Connecting to WiFi");
  show();
  WiFi.mode(WIFI_STA);
  openSetup(settings.code[0] == 0);
  WiFi.setAutoReconnect(true);
  udp.begin(PORT);
  message("Looking", "for your computer", "", "Is it switched on?");
}

void loop() {
  if (digitalRead(PIN_BUTTON) == HIGH) pressedSince = 0;
  else if (!pressedSince) pressedSince = millis() | 1;
  else if (millis() - pressedSince > HOLD_MS) openSetup(true);

  if (WiFi.status() != WL_CONNECTED) {
    screen.offline = 1;
  } else if (!found) {
    findComputer();
  } else if (!lastPoll || millis() - lastPoll > POLL_MS) {
    fetchNumbers();
    lastPoll = millis() | 1;
  }
  show();
  delay(15);
}

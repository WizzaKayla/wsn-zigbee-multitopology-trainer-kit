/*
 * STAR TOPOLOGY — END DEVICE 3 (ED3) FINAL v3
 *
 * SINKRONISASI XBEE (setting di XCTU):
 *   SM = 4    → Cyclic Sleep
 *   SP = AF0  → 2800 × 10ms = 28 detik sleep period
 *   SN = 1    → total sleep = 1 × 28 = 28 detik
 *   ST = ED8C → 60.748ms ≈ 60 detik XBee aktif
 *
 * Timeline satu siklus:
 *   [0 – 55 dtk]  → Kirim data (~27 paket @ 2 dtk)
 *   [55 – 58 dtk] → Kirim SLEEP, flush, siap masuk sleep
 *   [58 – 90 dtk] → Sleep 32 dtk (XBee 28 dtk + 4 dtk margin)
 *   [90 dtk]      → Wake up, 3 dummy packet, kirim data lagi
 *
 * PENTING:
 *   - DHT22 lepas / colok → resetSequence(), kirim ulang dari SEQ:1
 *   - Cabut power ESP32 → setup() selalu resetSequence(), fresh dari awal
 *   - LED merah saat sleep, hijau kedip saat kirim data
 *
 * PERUBAHAN v3 → v4:
 *   - Tambah delay offset 1333ms di setup() → geser slot ED3
 *   - Mencegah collision/tabrakan paket dengan ED1 & ED2
 *   - Slot ED1: t=0ms, ED2: t=667ms, ED3: t=1333ms
 */

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <DHT.h>

#define SCREEN_WIDTH  128
#define SCREEN_HEIGHT 64
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

#define DHTPIN    4
#define DHTTYPE   DHT22
DHT dht(DHTPIN, DHTTYPE);

#define LDR_PIN       27
#define LED_GREEN_PIN 12
#define LED_RED_PIN   14
#define BUZZER_PIN    13

#define RXD2 16
#define TXD2 17

// ── Timing — sinkron dengan XBee ──────────────────────────────
#define SEND_INTERVAL_MS   2000UL   // kirim tiap 2 detik
#define ACTIVE_DURATION_MS 55000UL  // aktif 55 detik (~27 paket)
                                    // 5 dtk margin sebelum ST (ED8C=60.7 dtk) timeout
#define SLEEP_DURATION_MS  32000UL  // sleep 32 dtk (XBee SP=AF0=28 dtk + 4 dtk margin)
// ─────────────────────────────────────────────────────────────

unsigned long lastSendMillis    = 0;
unsigned long activeStartMillis = 0;
int   sequence  = 0;
float temp = 0, hum = 0;
int   ldr  = 0;
bool  dhtOK     = false;
bool  dhtWasErr = false;

bool          greenBlinking = false;
unsigned long greenOnTime   = 0;
#define GREEN_BLINK_MS 150

void readSensors();
void sendData();
void updateOLED();
void showDHTError();
void showSleepOLED();
void showWakeOLED();
void handleGreenBlink();
void resetSequence();
void sendWakeUpDummy();

void setup() {
  Serial.begin(9600);
  Serial2.begin(9600, SERIAL_8N1, RXD2, TXD2);
  delay(1333); // ← OFFSET ED3: geser 1333ms agar tidak tabrakan dengan ED1 & ED2

  pinMode(LED_GREEN_PIN, OUTPUT);
  pinMode(LED_RED_PIN,   OUTPUT);
  pinMode(BUZZER_PIN,    OUTPUT);
  digitalWrite(LED_GREEN_PIN, LOW);
  digitalWrite(LED_RED_PIN,   LOW);
  digitalWrite(BUZZER_PIN,    LOW);

  dht.begin();
  pinMode(LDR_PIN, INPUT);

  Wire.begin();
  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    while (true);
  }
  display.clearDisplay();
  display.setTextColor(WHITE);
  display.display();
  delay(500);

  // Setiap power on / colok ulang → selalu mulai dari SEQ:1
  resetSequence();
  activeStartMillis = millis();
  lastSendMillis    = millis() - SEND_INTERVAL_MS; // langsung kirim di iterasi pertama
}

void resetSequence() {
  sequence       = 0;
  dhtWasErr      = false;
  dhtOK          = false;
  lastSendMillis = 0;
  Serial.println("[RESET] Sequence direset ke 0, mulai dari SEQ:1");
}

void loop() {
  unsigned long now = millis();
  handleGreenBlink();

  // ===== FASE AKTIF =====
  if (now - activeStartMillis < ACTIVE_DURATION_MS) {

    if (now - lastSendMillis >= SEND_INTERVAL_MS) {
      lastSendMillis = now;
      readSensors();

      if (!dhtOK) {
        // DHT error atau lepas
        digitalWrite(LED_RED_PIN,   HIGH);
        digitalWrite(LED_GREEN_PIN, LOW);
        showDHTError();
        Serial2.println("STAR_ED3|DHT_ERROR");
        Serial.println("[DHT_ERROR] Kirim notif ke coord");

        for (int i = 0; i < 3; i++) {
          digitalWrite(BUZZER_PIN, HIGH); delay(150);
          digitalWrite(BUZZER_PIN, LOW);  delay(150);
        }
        dhtWasErr = true;

      } else {
        // DHT pulih setelah error → reset sequence
        if (dhtWasErr) {
          Serial.println("[DHT OK] DHT pulih, reset sequence dari SEQ:1");
          resetSequence();
          dhtOK     = true;
          dhtWasErr = false;
          // Reset timer aktif juga agar full 55 detik dari awal lagi
          activeStartMillis = millis();
          lastSendMillis    = millis() - SEND_INTERVAL_MS;
        }

        digitalWrite(LED_RED_PIN,   LOW);
        digitalWrite(LED_GREEN_PIN, HIGH);
        greenBlinking = true;
        greenOnTime   = millis();
        sendData();
        updateOLED();
      }
    }

  // ===== FASE SLEEP =====
  } else {
    Serial.println("[SLEEP] Masuk mode sleep, kirim sinyal SLEEP ke coord");

    // Kirim sinyal SLEEP ke coord (3× supaya pasti diterima)
    for (int i = 0; i < 3; i++) {
      Serial2.println("STAR_ED3|SLEEP");
      Serial2.flush();
      delay(100);
    }
    delay(200);

    showSleepOLED();

    // LED MERAH nyala selama sleep
    digitalWrite(LED_GREEN_PIN, LOW);
    digitalWrite(LED_RED_PIN,   HIGH);
    digitalWrite(BUZZER_PIN,    LOW);

    // Sleep selama SLEEP_DURATION_MS
    delay(SLEEP_DURATION_MS);

    // ===== WAKE UP =====
    Serial.println("[WAKE UP] Bangun dari sleep, reset sequence & kirim dummy");
    resetSequence();

    // LED hijau saat wake up
    digitalWrite(LED_RED_PIN,   LOW);
    digitalWrite(LED_GREEN_PIN, HIGH);

    showWakeOLED();

    // Kirim dummy packets supaya XBee link ready sebelum data real
    sendWakeUpDummy();

    digitalWrite(LED_GREEN_PIN, LOW);

    activeStartMillis = millis();
    lastSendMillis    = millis() - SEND_INTERVAL_MS; // langsung kirim data real
  }
}

// 3 paket WAKE supaya link XBee ready — coord mengabaikan paket ini
void sendWakeUpDummy() {
  for (int i = 0; i < 3; i++) {
    Serial2.println("STAR_ED3|WAKE");
    Serial2.flush();
    delay(500);
  }
}

void handleGreenBlink() {
  if (greenBlinking && (millis() - greenOnTime >= GREEN_BLINK_MS)) {
    digitalWrite(LED_GREEN_PIN, LOW);
    greenBlinking = false;
  }
}

void readSensors() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  ldr     = digitalRead(LDR_PIN);
  if (isnan(t) || isnan(h)) {
    dhtOK = false;
  } else {
    dhtOK = true;
    temp  = t;
    hum   = h;
  }
}

void sendData() {
  sequence++;
  String data = "STAR_ED3";
  data += "|SEQ:" + String(sequence);
  data += "|T:"   + String(temp, 1);
  data += "|H:"   + String(hum,  0);
  data += "|L:"   + String(ldr);
  data += "|TS:"  + String(millis());
  Serial.println(data);
  Serial2.println(data);
}

void updateOLED() {
  display.clearDisplay();
  display.setTextSize(2);
  int16_t x1, y1; uint16_t w, h;
  display.getTextBounds("STAR ED3", 0, 0, &x1, &y1, &w, &h);
  display.setCursor((128 - w) / 2, 0);
  display.print("STAR ED3");
  display.setTextSize(1);
  display.setCursor(0, 22);
  display.print("Temp : "); display.print(temp, 1); display.print(" C");
  display.setCursor(0, 36);
  display.print("Hum  : "); display.print(hum, 0); display.print(" %");
  display.setCursor(0, 50);
  display.print("LDR  : ");
  display.print(ldr == 1 ? "GELAP" : "TERANG");
  display.display();
}

void showDHTError() {
  display.clearDisplay();
  display.setTextSize(2);
  display.setCursor(5, 0);
  display.print("!! ERROR !!");
  display.setTextSize(1);
  display.setCursor(0, 24);
  display.print("DHT22 tidak terdeteksi");
  display.setCursor(0, 36);
  display.print("Cek kabel sensor!");
  display.setCursor(0, 50);
  display.print("Restart dari SEQ:1...");
  display.display();
}

void showSleepOLED() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setCursor(20, 10);
  display.print("== MODE SLEEP ==");
  display.setCursor(5, 26);
  display.print("XBee sleep 28 detik");
  display.setCursor(5, 42);
  display.print("Kirim ulang saat");
  display.setCursor(5, 54);
  display.print("WAKE UP - SEQ:1");
  display.display();
}

void showWakeOLED() {
  display.clearDisplay();
  display.setTextSize(1);
  display.setCursor(20, 20);
  display.print("== WAKE UP ==");
  display.setCursor(5, 36);
  display.print("Mulai dari SEQ:1...");
  display.display();
}

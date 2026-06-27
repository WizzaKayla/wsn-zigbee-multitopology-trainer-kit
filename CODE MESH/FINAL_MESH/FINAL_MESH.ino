/*
 * MESH TOPOLOGY — COORDINATOR v2
 *
 * Diadaptasi dari STAR TOPOLOGY COORDINATOR v13
 * Update dari v1: Field VIA dihapus — kode sekarang sama persis dengan Star v13 & Tree v1
 *
 * Struktur topologi:
 *   ED1 ──┐
 *   ED2 ──┤── [XBee R1] ──┐
 *   ED3 ──┘   [XBee R2] ──┴── COORDINATOR
 *
 * CATATAN:
 * - Router (R1, R2) = XBee only, tidak perlu mikrokontroler, tidak perlu kode.
 *   Cukup setting di XCTU: CE=0 (Router), SM=0 (No Sleep), ID=sama PAN ID.
 * - Routing XBee bersifat transparan → koordinator tidak perlu tahu
 *   paket ED lewat router mana. Yang penting data ED1/ED2/ED3 sampai.
 * - Field VIA dihapus karena router tidak punya mikrokontroler,
 *   sehingga tidak bisa menulis VIA secara akurat (hanya hardcode di ED).
 *
 * FORMAT PAYLOAD ED:
 *   MESH_ED1|SEQ:12|T:28.5|H:65|L:1|TS:24000
 *   MESH_ED2|SEQ:7|T:27.0|H:70|L:0|TS:14000
 *   MESH_ED3|SEQ:5|T:29.1|H:68|L:1|TS:10000
 *
 * FORMAT CSV:
 *   No,SEQ,Node,Temp,Hum,LDR,Delay(ms),PDR(%),Throughput(bps)
 *
 * FORMAT LCD SENSOR (0x27):
 *   Row 0: "  MESH TOPOLOGY     "
 *   Row 1: "E1 T:28.5 H:65 L:G  "
 *   Row 2: "E2 T:27.0 H:70 L:T  "
 *   Row 3: "E3 T:29.1 H:68 L:G  "
 *
 * FORMAT LCD QoS (0x26):
 *   Row 0: " QOS MESH TOPOLOGY  "
 *   Row 1: "E1 D5ms P100% T298  "
 *   Row 2: "E2 D8ms P98% T276   "
 *   Row 3: "E3 D3ms P100% T301  "
 *
 * CATATAN DELAY (sama persis Star v13):
 *   gap   = millis()_koordinator_sekarang - millis()_koordinator_paket_sebelumnya
 *   delay = gap - SEND_INTERVAL (2000ms)
 *   Guard d < 500ms → buang outlier ekstrem
 *
 * PENTING: XBee Coordinator harus SM=0 (No Sleep)!
 *          XBee Router  harus CE=0, SM=0!
 */

#include <Wire.h>
#include <LiquidCrystal_I2C.h>

#define RXD2      16
#define TXD2      17
#define LED_RED   25
#define LED_GREEN 26

LiquidCrystal_I2C lcdSensor(0x27, 20, 4);
LiquidCrystal_I2C lcdQoS(0x26, 20, 4);

#define TIMEOUT_NODE      45000UL
#define SEND_INTERVAL     2000
#define GREEN_BLINK_MS    200
#define LCD_INTERVAL      300UL
#define NO_SIGNAL_TIMEOUT 8000UL

struct NodeData {
  float temp = 0, hum = 0;
  int   ldr  = 0;
  unsigned long lastReceive     = 0;
  unsigned long lastReceiveTime = 0;
  unsigned long lastTS          = 0;
  unsigned long throughputStart = 0;
  unsigned long bytes           = 0;
  float totalDelay  = 0;
  float avgDelay    = 0;
  float throughput  = 0;
  float pdr         = 0;
  int   received    = 0;
  int   expectedSeq = 1;
  int   lastSeq     = 0;
  bool  active      = false;
  bool  sleeping    = false;
};

NodeData ed1, ed2, ed3;
String        incomingData = "";
int           csvNo        = 0;

bool          greenBlinking = false;
unsigned long greenOnTime   = 0;

unsigned long lastDisplaySensor = 0;
unsigned long lastDisplayQoS    = 0;

// ===================== PROTOTYPES =====================
void receiveData();
void processNode(NodeData &nd, const char* name, int seq, float t, float h, int l, int len, unsigned long ts);
void setSleeping(NodeData &nd, unsigned long now);
void resetNode(NodeData &nd, unsigned long now);
void calculateQoS(NodeData &nd, int seq, unsigned long now, int dataLen, unsigned long ts);
void checkTimeout();
void handleGreenBlink();
void setRedLED();
void displayLCD();
void displayQoS();
void printCSV(const char* node, NodeData &nd, int seq);
float getValue(String data, String key);
void lcdPrintRow(LiquidCrystal_I2C &lcd, int row, String text);
String buildSensorRow(NodeData &nd, const char* label);
String buildQoSRow(NodeData &nd, const char* label);

// ===================== SETUP =====================

void setup() {
  Serial.begin(9600);
  Serial2.begin(9600, SERIAL_8N1, RXD2, TXD2);

  lcdSensor.init(); lcdSensor.backlight();
  lcdQoS.init();    lcdQoS.backlight();

  lcdSensor.clear();
  lcdSensor.setCursor(2, 0); lcdSensor.print("MESH TOPOLOGY");
  lcdPrintRow(lcdSensor, 1, "E1 T:-- H:-- L:-    ");
  lcdPrintRow(lcdSensor, 2, "E2 T:-- H:-- L:-    ");
  lcdPrintRow(lcdSensor, 3, "E3 T:-- H:-- L:-    ");

  lcdQoS.clear();
  lcdQoS.setCursor(1, 0); lcdQoS.print("QOS MESH TOPOLOGY");
  lcdPrintRow(lcdQoS, 1, "E1 D0ms P0% T0      ");
  lcdPrintRow(lcdQoS, 2, "E2 D0ms P0% T0      ");
  lcdPrintRow(lcdQoS, 3, "E3 D0ms P0% T0      ");

  pinMode(LED_RED,   OUTPUT);
  pinMode(LED_GREEN, OUTPUT);
  digitalWrite(LED_RED,   HIGH);
  digitalWrite(LED_GREEN, LOW);

  Serial.println("No,SEQ,Node,Temp,Hum,LDR,Delay(ms),PDR(%),Throughput(bps)");
}

// ===================== LOOP =====================

void loop() {
  receiveData();
  checkTimeout();
  handleGreenBlink();
  displayLCD();
  displayQoS();
}

// ===================== LED =====================

void setRedLED() {
  greenBlinking = false;
  digitalWrite(LED_GREEN, LOW);
  digitalWrite(LED_RED,   HIGH);
}

void handleGreenBlink() {
  if (!greenBlinking) return;
  if (millis() - greenOnTime >= GREEN_BLINK_MS) {
    greenBlinking = false;
    digitalWrite(LED_GREEN, LOW);
    bool anySleep   = ed1.sleeping || ed2.sleeping || ed3.sleeping;
    bool noneActive = !ed1.active && !ed2.active && !ed3.active;
    if (anySleep || noneActive) {
      digitalWrite(LED_RED, HIGH);
    } else {
      digitalWrite(LED_RED, LOW);
    }
  }
}

// ===================== RECEIVE =====================

void receiveData() {
  while (Serial2.available()) {
    char c = Serial2.read();
    if (c == '\n') {
      incomingData.trim();
      if (incomingData.length() == 0) { incomingData = ""; return; }

      unsigned long now = millis();
      bool isED1 = incomingData.indexOf("ED1") >= 0;
      bool isED2 = incomingData.indexOf("ED2") >= 0;
      bool isED3 = incomingData.indexOf("ED3") >= 0;

      // ── SLEEP signal ──
      if (incomingData.indexOf("SLEEP") >= 0) {
        if (isED1) setSleeping(ed1, now);
        if (isED2) setSleeping(ed2, now);
        if (isED3) setSleeping(ed3, now);
        setRedLED();
        incomingData = "";
        return;
      }

      // ── WAKE signal → abaikan, tunggu data real ──
      if (incomingData.indexOf("WAKE") >= 0) {
        if (isED1 && ed1.sleeping) ed1.lastReceive = now;
        if (isED2 && ed2.sleeping) ed2.lastReceive = now;
        if (isED3 && ed3.sleeping) ed3.lastReceive = now;
        incomingData = "";
        return;
      }

      // ── DHT_ERROR signal ──
      if (incomingData.indexOf("DHT_ERROR") >= 0) {
        if (isED1) { resetNode(ed1, now); Serial.println("# [DHT_ERROR] ED1 - sensor mati, menunggu data pulih..."); }
        if (isED2) { resetNode(ed2, now); Serial.println("# [DHT_ERROR] ED2 - sensor mati, menunggu data pulih..."); }
        if (isED3) { resetNode(ed3, now); Serial.println("# [DHT_ERROR] ED3 - sensor mati, menunggu data pulih..."); }
        setRedLED();
        incomingData = "";
        return;
      }

      // ── Data normal ──
      int   seq  = (int)getValue(incomingData, "SEQ:");
      float temp = getValue(incomingData, "T:");
      float hum  = getValue(incomingData, "H:");
      int   ldr  = (int)getValue(incomingData, "L:");
      unsigned long ts = (unsigned long)getValue(incomingData, "TS:");

      // Data tidak valid (T=0 & H=0) → reset
      if (temp == 0.0 && hum == 0.0) {
        if (isED1) { resetNode(ed1, now); Serial.println("# [INVALID_DATA] ED1 - data T&H nol, node direset"); }
        if (isED2) { resetNode(ed2, now); Serial.println("# [INVALID_DATA] ED2 - data T&H nol, node direset"); }
        if (isED3) { resetNode(ed3, now); Serial.println("# [INVALID_DATA] ED3 - data T&H nol, node direset"); }
        setRedLED();
        incomingData = "";
        return;
      }

      // LED hijau kedip
      digitalWrite(LED_RED,   LOW);
      digitalWrite(LED_GREEN, HIGH);
      greenBlinking = true;
      greenOnTime   = millis();

      if      (isED1) processNode(ed1, "ED1", seq, temp, hum, ldr, incomingData.length(), ts);
      else if (isED2) processNode(ed2, "ED2", seq, temp, hum, ldr, incomingData.length(), ts);
      else if (isED3) processNode(ed3, "ED3", seq, temp, hum, ldr, incomingData.length(), ts);

      incomingData = "";
    } else {
      incomingData += c;
      if (incomingData.length() > 200) incomingData = "";
    }
  }
}

// ===================== NODE LOGIC =====================

void setSleeping(NodeData &nd, unsigned long now) {
  nd.temp = 0; nd.hum = 0; nd.ldr = 0;
  nd.avgDelay = 0; nd.pdr = 0; nd.throughput = 0;
  nd.bytes = 0; nd.totalDelay = 0; nd.received = 0;
  nd.lastReceive     = now;
  nd.lastReceiveTime = 0;
  nd.sleeping        = true;
  nd.active          = true;
}

void processNode(NodeData &nd, const char* name, int seq, float temp, float hum, int ldr, int dataLen, unsigned long ts) {
  unsigned long now = millis();

  if (!nd.active || nd.sleeping) {
    if (nd.sleeping) {
      Serial.print("# [WAKE_UP] "); Serial.print(name); Serial.println(" - bangun dari sleep, SEQ reset & QoS fresh");
    } else {
      Serial.print("# [NODE_RESET] "); Serial.print(name); Serial.println(" - node aktif pertama kali / setelah reset");
    }
    nd.throughputStart = now;
    nd.bytes           = 0;
    nd.totalDelay      = 0;
    nd.avgDelay        = 0;
    nd.throughput      = 0;
    nd.pdr             = 0;
    nd.received        = 0;
    nd.expectedSeq     = seq;
    nd.lastSeq         = 0;
    nd.lastReceive     = 0;
    nd.lastReceiveTime = 0;
    nd.lastTS          = 0;
    nd.active          = true;
    nd.sleeping        = false;
  }

  nd.temp = temp;
  nd.hum  = hum;
  nd.ldr  = ldr;
  calculateQoS(nd, seq, now, dataLen, ts);
  csvNo++;
  printCSV(name, nd, seq);
}

void resetNode(NodeData &nd, unsigned long now) {
  nd.lastReceive     = 0;
  nd.lastReceiveTime = 0;
  nd.lastTS          = 0;
  nd.throughputStart = now;
  nd.bytes = 0; nd.totalDelay = 0;
  nd.avgDelay = 0; nd.throughput = 0; nd.pdr = 0;
  nd.received = 0; nd.expectedSeq = 1; nd.lastSeq = 0;
  nd.temp = 0; nd.hum = 0; nd.ldr = 0;
  nd.active = false; nd.sleeping = false;
}

void calculateQoS(NodeData &nd, int seq, unsigned long now, int dataLen, unsigned long ts) {
  // Sama persis Star v13: pakai timestamp koordinator
  if (nd.lastReceiveTime > 0) {
    float gap = (float)(now - nd.lastReceiveTime);
    if (seq == nd.lastSeq + 1 && gap < 10000) {
      float d = gap - (float)SEND_INTERVAL;
      if (d > 0 && d < 500) {
        nd.totalDelay += d;
      }
    }
  }
  nd.lastReceiveTime = now;
  nd.lastTS          = ts;
  nd.lastReceive     = now;

  nd.received++;
  nd.avgDelay = (nd.received > 1) ? (nd.totalDelay / (nd.received - 1)) : 0;

  int totalExpected = seq - nd.expectedSeq + 1;
  if (totalExpected > 0) {
    nd.pdr = ((float)nd.received / (float)totalExpected) * 100.0;
    if (nd.pdr > 100.0) nd.pdr = 100.0;
  }
  nd.lastSeq = seq;
  nd.bytes  += dataLen;
  float t = (millis() - nd.throughputStart) / 1000.0;
  if (t > 0) nd.throughput = (nd.bytes * 8.0) / t;
}

void checkTimeout() {
  unsigned long now = millis();
  auto check = [&](NodeData &nd) {
    if (nd.sleeping) return;
    if (nd.active && nd.lastReceive > 0) {
      if (now - nd.lastReceive > TIMEOUT_NODE) {
        resetNode(nd, now);
        setRedLED();
      }
    }
  };
  check(ed1); check(ed2); check(ed3);
}

// ===================== CSV =====================

void printCSV(const char* node, NodeData &nd, int seq) {
  Serial.print(csvNo);            Serial.print(",");
  Serial.print(seq);              Serial.print(",");
  Serial.print(node);             Serial.print(",");
  Serial.print(nd.temp, 1);       Serial.print(",");
  Serial.print(nd.hum,  0);       Serial.print(",");
  Serial.print(nd.ldr);           Serial.print(",");
  Serial.print(nd.avgDelay, 1);   Serial.print(",");
  Serial.print(nd.pdr,  1);       Serial.print(",");
  Serial.println(nd.throughput, 1);
}

// ===================== LCD =====================

void lcdPrintRow(LiquidCrystal_I2C &lcd, int row, String text) {
  while ((int)text.length() < 20) text += ' ';
  lcd.setCursor(0, row);
  lcd.print(text.substring(0, 20));
}

String buildSensorRow(NodeData &nd, const char* label) {
  char buf[21];
  if (nd.sleeping) {
    snprintf(buf, sizeof(buf), "%-2s [MODE SLEEP]     ", label);
    return String(buf);
  }
  if (!nd.active) {
    snprintf(buf, sizeof(buf), "%-2s T:-- H:-- L:-   ", label);
    return String(buf);
  }
  if (nd.lastReceive > 0 && (millis() - nd.lastReceive) > NO_SIGNAL_TIMEOUT) {
    snprintf(buf, sizeof(buf), "%-2s  [NO SIGNAL]     ", label);
    return String(buf);
  }
  snprintf(buf, sizeof(buf), "%-2s T:%.1f H:%.0f L:%c ",
    label, nd.temp, nd.hum, nd.ldr ? 'G' : 'T');
  return String(buf);
}

String buildQoSRow(NodeData &nd, const char* label) {
  char buf[21];
  if (nd.sleeping) {
    snprintf(buf, sizeof(buf), "%-2s    [FINISH]      ", label);
    return String(buf);
  }
  if (!nd.active) {
    snprintf(buf, sizeof(buf), "%-2s D0ms P0%% T0     ", label);
    return String(buf);
  }
  if (nd.lastReceive > 0 && (millis() - nd.lastReceive) > NO_SIGNAL_TIMEOUT) {
    snprintf(buf, sizeof(buf), "%-2s  [NO SIGNAL]     ", label);
    return String(buf);
  }
  int d = (int)nd.avgDelay;   if (d > 999) d = 999;
  int p = (int)nd.pdr;        if (p > 100) p = 100;
  int t = (int)nd.throughput; if (t > 999) t = 999;
  snprintf(buf, sizeof(buf), "%-2s D%dms P%d%% T%d",
           label, d, p, t);
  return String(buf);
}

void displayLCD() {
  if (millis() - lastDisplaySensor < LCD_INTERVAL) return;
  lastDisplaySensor = millis();
  lcdPrintRow(lcdSensor, 1, buildSensorRow(ed1, "E1"));
  lcdPrintRow(lcdSensor, 2, buildSensorRow(ed2, "E2"));
  lcdPrintRow(lcdSensor, 3, buildSensorRow(ed3, "E3"));
}

void displayQoS() {
  if (millis() - lastDisplayQoS < LCD_INTERVAL) return;
  lastDisplayQoS = millis();
  lcdPrintRow(lcdQoS, 1, buildQoSRow(ed1, "E1"));
  lcdPrintRow(lcdQoS, 2, buildQoSRow(ed2, "E2"));
  lcdPrintRow(lcdQoS, 3, buildQoSRow(ed3, "E3"));
}

// ===================== UTIL =====================

float getValue(String data, String key) {
  int start = data.indexOf(key);
  if (start == -1) return 0;
  start += key.length();
  int end = data.indexOf("|", start);
  if (end == -1) end = data.length();
  return data.substring(start, end).toFloat();
}

/*
 * Cogniseq — firmware
 * ---------------------------------------------------------------------------
 * A four-button visuospatial sequence task (Simon-style) used as a bedside
 * screen of sustained attention and working memory, the cognitive domains
 * that are disrupted first in delirium.
 *
 * Each level adds one step to a random light/tone sequence. The player
 * repeats it. Response latency for every press is timed on the device and
 * streamed over USB serial as machine-readable CSV events (see PROTOCOL
 * below), which the Python logger turns into session- and trial-level data.
 *
 * Hardware: Arduino Uno (or compatible). Each of the four I/O pins is shared
 * between an LED (driven as OUTPUT) and a push-button (read as INPUT, reads
 * HIGH when pressed). A passive piezo buzzer is on SPEAKER_PIN. See
 * docs/hardware.md for the wiring.
 *
 * ---------------------------------------------------------------------------
 * PROTOCOL (one event per line, 9600 baud; lines starting with '#' are
 * human-readable comments and are ignored by the logger)
 *
 *   HELLO,cogniseq,<fw_version>
 *   READY                                       waiting for start button
 *   GAME_START
 *   LEVEL,<level>,<allowed_ms>                  new sequence presented
 *   SEQ,<level>,<playback_ms>
 *   PRESS,<level>,<step>,<button>,<correct>,<latency_ms>
 *   MISS,<level>,<WRONG|TIMEOUT>,<retry>        retry=1 -> second chance given
 *   LEVEL_DONE,<level>,<used_retry>
 *   GAME_END,<score>,<duration_ms>              score = longest sequence recalled
 *
 * latency_ms is measured from the end of the cue (or the previous correct
 * press) to the button press.
 */

#define FW_VERSION "2.0.0"

// ---------------------------------------------------------------- settings --
// Adaptive response window: generous for older adults, scales with length.
//   allowed time = BASE_WAIT_MS + PER_STEP_MS * sequence length
const unsigned long BASE_WAIT_MS = 10000;   // 10 s
const unsigned long PER_STEP_MS  = 5000;    // +5 s per item in the sequence

const unsigned int  CUE_ON_MS    = 500;     // how long each light stays on
const unsigned int  CUE_GAP_MS   = 250;     // gap between lights
const unsigned int  NEXT_LEVEL_DELAY_MS = 1500;

const byte MAX_LEN     = 64;                // ceiling on sequence length
const byte NUM_BUTTONS = 4;
const byte PINS[NUM_BUTTONS] = {2, 13, 10, 8};   // shared LED/button pins
const byte START_BUTTON = 0;                     // index into PINS
const byte SPEAKER_PIN  = 5;

// One tone per button so the sequence can be followed by ear as well as by
// eye. Low-to-mid frequencies are used because age-related hearing loss
// affects high frequencies first.
const unsigned int TONES[NUM_BUTTONS] = {330, 262, 220, 165};  // E4 C4 A3 E3
const unsigned int ERROR_TONE = 110;

// ------------------------------------------------------------------ state --
byte sequence[MAX_LEN];       // stored as button indices 0..3
byte curLen = 0;              // current sequence length (= level)
byte step = 0;                // how many items the player has repeated so far
byte lastPressed = 0;         // index of the button currently held
byte expected = 0;            // index the player should press next

bool gameStarted = false;
bool awaitingInput = false;   // true during the player's turn
bool buttonDown = false;      // debounce: wait for release before next read
bool pressWasWrong = false;
bool usedRetry = false;       // second chance already used on this level

unsigned long cueEndTime = 0;     // start of the current latency window
unsigned long gameStartTime = 0;
unsigned long blinkTime = 0;
bool blinkState = false;

// ---------------------------------------------------------------- helpers --
void setAllPinModes(byte mode) {
  for (byte i = 0; i < NUM_BUTTONS; i++) pinMode(PINS[i], mode);
}

void writeAllLeds(byte val) {
  for (byte i = 0; i < NUM_BUTTONS; i++) digitalWrite(PINS[i], val);
}

void playTone(unsigned int freq, unsigned int ms) {
  tone(SPEAKER_PIN, freq, ms);
  delay(ms);
  noTone(SPEAKER_PIN);
}

void beep(unsigned int ms) {
  playTone(880, ms);
}

unsigned long allowedTime() {
  return BASE_WAIT_MS + PER_STEP_MS * (unsigned long)curLen;
}

// Flash every LED together. Slow = new game, fast = game over.
void flashAll(unsigned int periodMs) {
  setAllPinModes(OUTPUT);
  for (byte i = 0; i < 5; i++) {
    writeAllLeds(HIGH);
    beep(50);
    delay(periodMs);
    writeAllLeds(LOW);
    delay(periodMs);
  }
}

// Bring pins back to a known LOW state before reading the buttons, so the
// charge left from driving the LEDs is not read as a press.
void prepareToRead() {
  setAllPinModes(OUTPUT);
  writeAllLeds(LOW);
  delay(5);
  setAllPinModes(INPUT);
  delay(10);
}

// ------------------------------------------------------------- game flow --
// Blink the start button until it is pressed. Returns true on press.
bool startButtonPressed() {
  byte pin = PINS[START_BUTTON];

  pinMode(pin, OUTPUT);
  if (millis() - blinkTime >= 500) {
    blinkState = !blinkState;
    blinkTime = millis();
    digitalWrite(pin, blinkState ? HIGH : LOW);
  }
  pinMode(pin, INPUT);
  bool pressed = digitalRead(pin) == HIGH;
  pinMode(pin, OUTPUT);
  digitalWrite(pin, blinkState ? HIGH : LOW);

  if (pressed) {
    digitalWrite(pin, LOW);
    beep(50);
    delay(200);
  }
  return pressed;
}

void announceReady() {
  gameStarted = false;
  blinkTime = millis();
  Serial.println(F("READY"));
  Serial.println(F("# Press button 1 to start"));
}

void newGame() {
  flashAll(500);
  curLen = 0;
  step = 0;
  awaitingInput = false;
  buttonDown = false;
  pressWasWrong = false;
  usedRetry = false;
  gameStartTime = millis();
  Serial.println(F("GAME_START"));
}

void playSequence() {
  unsigned long start = millis();
  setAllPinModes(OUTPUT);
  writeAllLeds(LOW);
  for (byte i = 0; i < curLen; i++) {
    byte b = sequence[i];
    digitalWrite(PINS[b], HIGH);
    playTone(TONES[b], CUE_ON_MS);
    digitalWrite(PINS[b], LOW);
    delay(CUE_GAP_MS);
  }
  Serial.print(F("SEQ,"));
  Serial.print(curLen);
  Serial.print(',');
  Serial.println(millis() - start);
}

void endGame(byte score) {
  Serial.print(F("GAME_END,"));
  Serial.print(score);
  Serial.print(',');
  Serial.println(millis() - gameStartTime);

  flashAll(50);           // fast flash = game over
  delay(1000);
  playSequence();         // show the sequence they were working on
  delay(1000);
  announceReady();
}

// A wrong press or a timeout. The first miss on a level earns one replay;
// the second ends the game.
void handleMiss(const __FlashStringHelper *reason) {
  bool retry = !usedRetry;
  Serial.print(F("MISS,"));
  Serial.print(curLen);
  Serial.print(',');
  Serial.print(reason);
  Serial.print(',');
  Serial.println(retry ? 1 : 0);

  playTone(ERROR_TONE, 300);

  if (retry) {
    usedRetry = true;
    step = 0;
    buttonDown = false;
    pressWasWrong = false;
    delay(500);
    beep(100);
    delay(300);
    beep(100);              // double beep = "watch again"
    delay(500);
    playSequence();
    beep(50);
    cueEndTime = millis();
  } else {
    endGame(curLen - 1);    // score = last level fully completed
  }
}

void logPress(byte button, bool correct, unsigned long latency) {
  Serial.print(F("PRESS,"));
  Serial.print(curLen);
  Serial.print(',');
  Serial.print(step + (correct ? 0 : 1));   // 1-based step number
  Serial.print(',');
  Serial.print(button);
  Serial.print(',');
  Serial.print(correct ? 1 : 0);
  Serial.print(',');
  Serial.println(latency);
}

// ------------------------------------------------------------------ main --
void setup() {
  delay(3000);
  Serial.begin(9600);
  randomSeed(analogRead(A0));   // seed once from a floating analog pin
  setAllPinModes(OUTPUT);
  writeAllLeds(LOW);
  Serial.print(F("HELLO,cogniseq,"));
  Serial.println(F(FW_VERSION));
  announceReady();
}

void loop() {
  if (!gameStarted) {
    if (startButtonPressed()) {
      gameStarted = true;
      newGame();
    }
    return;
  }

  // ---- Device's turn: extend the sequence and present it ----
  if (!awaitingInput) {
    if (curLen >= MAX_LEN) {          // ceiling reached: perfect game
      endGame(curLen);
      return;
    }
    sequence[curLen++] = random(0, NUM_BUTTONS);
    usedRetry = false;
    step = 0;

    Serial.print(F("LEVEL,"));
    Serial.print(curLen);
    Serial.print(',');
    Serial.println(allowedTime());

    playSequence();
    beep(50);                          // "your turn"
    awaitingInput = true;
    cueEndTime = millis();
    return;
  }

  // ---- Player's turn ----
  prepareToRead();

  if (!buttonDown && millis() - cueEndTime > allowedTime()) {
    handleMiss(F("TIMEOUT"));
    return;
  }

  if (!buttonDown) {
    expected = sequence[step];
    for (byte i = 0; i < NUM_BUTTONS; i++) {
      if (digitalRead(PINS[i]) != HIGH) continue;

      unsigned long latency = millis() - cueEndTime;
      bool correct = (i == expected);
      lastPressed = i;
      buttonDown = true;
      pressWasWrong = !correct;
      logPress(i, correct, latency);
      tone(SPEAKER_PIN, correct ? TONES[i] : ERROR_TONE, 150);
      if (correct) {
        step++;
        cueEndTime = millis();
      }
      break;                           // one press per scan
    }
    return;
  }

  // A button is held: wait for release before acting on it.
  if (digitalRead(PINS[lastPressed]) == LOW) {
    buttonDown = false;
    delay(20);                         // debounce

    if (pressWasWrong) {
      handleMiss(F("WRONG"));
      return;
    }
    if (step == curLen) {
      Serial.print(F("LEVEL_DONE,"));
      Serial.print(curLen);
      Serial.print(',');
      Serial.println(usedRetry ? 1 : 0);
      awaitingInput = false;
      delay(NEXT_LEVEL_DELAY_MS);
    }
  }
}

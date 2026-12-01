# Hardware

> 📷 _TODO: add a photo of the built device and a wiring diagram (e.g. from Fritzing or Tinkercad) here._

## Parts

| Qty | Part |
|---|---|
| 1 | Arduino Uno (or compatible) + USB cable |
| 4 | LEDs, ideally four distinct colours |
| 4 | Momentary push-buttons (large buttons are easier for older users) |
| 4 | Current-limiting resistors for the LEDs (220–330 Ω) |
| 4 | Pull-down resistors for the buttons (10 kΩ) |
| 1 | Passive piezo buzzer |
| – | Breadboard and jumper wires |

## Pin map

| Button / LED | Arduino pin | Tone |
|---|---|---|
| 1 (start button) | D2 | 330 Hz (E4) |
| 2 | D13 | 262 Hz (C4) |
| 3 | D10 | 220 Hz (A3) |
| 4 | D8 | 165 Hz (E3) |
| Buzzer | D5 | |
| Random seed | A0 (left unconnected) | |

## Shared LED/button pins

Each of the four pins does two jobs. The firmware switches it to **OUTPUT** to light the LED and to **INPUT** to read the button, and a pressed button reads **HIGH**:

- **LED:** pin → resistor → LED → GND
- **Button:** 5V → button → pin, with a 10 kΩ pull-down from the pin to GND

Before every scan, the firmware briefly drives all pins LOW (`prepareToRead()`). This drains any charge left over from lighting the LEDs, so it isn't misread as a press.

> Check this against your own build. The sketch only assumes that a pressed button reads HIGH on its pin.

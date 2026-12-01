# Cogniseq

**A low-cost, Arduino-based bedside task for tracking attention in older hospital patients at risk of delirium.**

Cogniseq is a four-button light-and-tone sequence game (Simon-style). Each round adds one step to a random sequence, and the player repeats it. The device times every button press on board and streams the events over USB. A Python logger saves them as session-level and press-level data, and an analysis script compares each block of sessions with the patient's **own baseline**, broken down by **time of day**.

<p align="center">
  <img src="docs/images/demo_simulated_patient.png" width="900" alt="Cogniseq summary figure for a simulated participant">
  <br><em>Example output on <b>simulated</b> data: a participant whose span falls and whose response times slow and become more variable in an evening block (POD1-pm), then recover the next morning.</em>
</p>

> ⚠️ **Research prototype.** This is not a medical device and has not been clinically validated. It does not diagnose delirium. Delirium is diagnosed clinically, for example with the CAM, 4AT or DSM-5 criteria.

---

## Why delirium?

Delirium is an acute, fluctuating disturbance of attention and awareness, usually triggered by illness, surgery or medication. It is common in older inpatients: a 45-hospital UK study found DSM-5 delirium in **14.7%** of patients aged 65+ within 48 hours of admission, and concluded that it is still under-recognised ([Geriatric Medicine Research Collaborative, *BMC Medicine* 2019](https://doi.org/10.1186/s12916-019-1458-7)). Estimates suggest **50–75%** of cases are missed or misdiagnosed in acute hospitals ([Bellelli et al., *Age and Ageing* 2014](https://academic.oup.com/ageing/article/43/4/496/2812210)).

Two features make delirium hard to catch with one-off bedside checks:

1. **Inattention is the core deficit.** Standard screens such as the 4AT and CAM-ICU include a short attention test (e.g. months of the year backwards).
2. **It fluctuates.** A patient can seem lucid on the morning round and be confused by evening.

Cogniseq is built around those two features. The task is a short test of sustained attention and working memory that a patient can repeat as often as needed. It produces objective numbers (span, response latency, response variability), and the analysis looks for *change from the same person's baseline* and *variation across the day*, not a single pass/fail score.

## What it measures

| Metric | What it reflects | How it's computed |
|---|---|---|
| **Span** | Working memory / attention capacity | Longest sequence correctly repeated in a game |
| **Median latency** | Processing speed | Time from end of cue (or previous correct press) to each correct press, measured **on the Arduino** |
| **Latency CV** | Attentional lapses / consistency | SD ÷ mean of correct-press latencies within a game |
| **Wrong presses, timeouts** | Errors of commission and omission | Counted per game |
| **Time of day** | Fluctuating course | Span grouped by hour |
| **Change from baseline** | Acute change | z-score of each block's mean against the participant's baseline sessions (flag at \|z\| ≥ 2, exploratory) |

### Accessibility for older adults

- **Generous, adaptive response window:** 10 s plus 5 s for each item in the sequence.
- **Second chance:** the first mistake on a level replays the sequence instead of ending the game.
- **Each button has its own LED and its own tone,** so the sequence can be followed by eye or by ear. Tones are low to mid frequency (165–330 Hz) because age-related hearing loss affects high frequencies first.
- **One-button start** (the start button blinks), with distinct audio cues for "your turn", "mistake" and "game over".

## How it works

```mermaid
flowchart LR
    A[Arduino Uno<br/>4 LED-buttons + buzzer] -- "USB serial<br/>CSV events" --> B[logger.py]
    B --> C[(sessions.csv<br/>presses.csv<br/>raw/*.log)]
    C --> D[analyze.py]
    D --> E[summary figure<br/>+ markdown report]
    S[simulate.py] -. "demo / testing<br/>without hardware" .-> B
```

The firmware emits one event per line, for example `PRESS,<level>,<step>,<button>,<correct>,<latency_ms>`. The full protocol is documented at the top of [`firmware/cogniseq/cogniseq.ino`](firmware/cogniseq/cogniseq.ino). Every raw line is also saved with a timestamp, so any session can be re-processed later with `--replay`.

## Repository layout

```
firmware/cogniseq/cogniseq.ino   Arduino sketch (C++)
cogniseq/protocol.py             hardware-free parser: serial events -> session/press records
cogniseq/logger.py               live serial logger + replay of saved logs
cogniseq/analyze.py              baseline comparison, time-of-day analysis, figure + report
cogniseq/simulate.py             generates a simulated raw log for demos/tests
data/sample/                     pilot data recorded with firmware v1
docs/hardware.md                 parts list and wiring
docs/images/                     figures used in this README
tests/                           pytest suite (parser, replay round-trip, analysis)
legacy/v1/                       original v1 scripts, sketch, and figures (kept for reference)
```

## Quick start

### 1. Hardware

Build the circuit in [`docs/hardware.md`](docs/hardware.md), then open `firmware/cogniseq/cogniseq.ino` in the Arduino IDE and upload it to an Uno.

### 2. Software

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Record sessions

```bash
# port is auto-detected; pass --port /dev/cu.usbmodemXXXX if needed
python -m cogniseq.logger --participant P01 --condition baseline
python -m cogniseq.logger --participant P01 --condition POD1-pm
```

Use **de-identified codes only** for `--participant`, never names or medical record numbers.

### 4. Analyse

```bash
python -m cogniseq.analyze --participant P01 --out reports/P01
```

This writes `reports/P01/cogniseq_summary.png` and `reports/P01/report.md`, which contains a per-block table and a change-from-baseline table.

### No hardware? Run the demo

```bash
python -m cogniseq.simulate --out data/demo/raw/SIM01.log
python -m cogniseq.logger --replay data/demo/raw/SIM01.log --participant SIM01 --data-dir data/demo
python -m cogniseq.analyze --sessions data/demo/sessions.csv --out reports/demo
```

### Tests

```bash
pytest
```

## Pilot data

`data/sample/pilot_sessions_2025-11-23_v1.csv` holds 46 games recorded during development testing with the first version of the firmware and logger. Span ranged from 0 to 23 (7 games ended at 0, mostly false starts).

<p align="center"><img src="docs/images/pilot_v1_span.png" width="850" alt="Span per session and by hour, pilot data"></p>

The v1 logger timed "reaction time" on the PC from the start of each level. That figure included sequence playback and every earlier press, so the analysis excludes it. Version 2 fixes this by timing each press on the Arduino.

## Data dictionary

**`sessions.csv`**: one row per game

| Column | Description |
|---|---|
| `session_id` | `<participant>-<YYYYmmdd-HHMMSS>-<n>` |
| `participant`, `condition` | De-identified code; block label (e.g. `baseline`, `POD1-am`) |
| `started_at`, `ended_at`, `hour` | Local timestamps; hour the game started |
| `score` | Span (longest sequence fully repeated) |
| `duration_s` | Game duration measured on the device |
| `presses`, `correct_presses`, `wrong_presses`, `timeouts`, `retries_used` | Counts |
| `mean_latency_ms`, `median_latency_ms`, `sd_latency_ms`, `cv_latency` | Over correct presses |
| `firmware` | Firmware version reported by the device |

**`presses.csv`**: one row per button press: `session_id, participant, level, step, button, correct, latency_ms, retry_attempt`.

## Limitations

- **Not validated.** Agreement with CAM/4AT and test–retest reliability have not been measured, and the |z| ≥ 2 flag is a placeholder rule.
- **Motor and vision confounds.** Tremor, arthritis, poor vision or hearing, sedation and unfamiliarity with games all affect scores independently of delirium.
- **Practice effects.** Repeated play improves span, so baselines should be collected after a few familiarisation games.
- **Pilot data is from development testing** on one day, not from patients.
- Any use with patients needs research ethics approval, informed consent (or a substitute decision-maker's consent), and infection-control-compatible hardware.

## Roadmap

- [ ] Validation study design: concurrent CAM/4AT scoring alongside Cogniseq sessions
- [ ] Enclosure with large, wipeable, high-contrast buttons
- [ ] Bluetooth/Wi-Fi logging so no laptop is needed at the bedside
- [ ] Per-participant familiarisation protocol and practice-effect correction
- [ ] Ward-level dashboard showing each patient's trend against their own baseline

## Tech stack

C++ (Arduino) · Python · pySerial · pandas · NumPy · Matplotlib · pytest

## License

MIT. See [LICENSE](LICENSE).

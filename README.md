# Cogniseq

Cogniseq is an Arduino memory game that measures attention and working memory. It's a four-button light-and-tone sequence task: each round adds one step, and the player repeats the sequence. The device times each button press itself and sends the events over USB. A Python logger saves the data, and an analysis script compares each person's sessions with their own baseline, broken down by time of day.

It was built as a screening prototype for hospital delirium, which causes fluctuating attention problems in older patients.

![Example summary figure on simulated data](docs/images/demo_simulated_patient.png)

*The figure above uses simulated data, not real participants.*

> **Research prototype.** Cogniseq is not a medical device and hasn't been clinically validated. It doesn't diagnose delirium. Delirium is diagnosed clinically, using tools such as the CAM, 4AT, or DSM-5 criteria.

## Features

- Four-button sequence game with a response window that grows with the sequence length
- Each press timed on the Arduino, with a second chance after the first mistake
- Each button has its own LED and tone, so the sequence can be followed by eye or by ear
- Live serial logger, with replay of saved raw logs
- Analysis of span, response latency, and response variability, with a summary figure and markdown report
- Simulator for running the full pipeline without hardware
- Pytest suite for the parser, replay, and analysis

## Metrics

| Metric | Description |
|---|---|
| Span | Longest sequence correctly repeated in a game |
| Median latency | Median time to each correct press, measured on the Arduino |
| Latency CV | Standard deviation divided by mean latency within a game |
| Wrong presses, timeouts | Errors and missed responses per game |
| Time of day | Span grouped by the hour the game started |
| Change from baseline | Block mean compared with the participant's baseline sessions as a z-score (flagged at \|z\| ≥ 2, an exploratory threshold) |

## Repository layout

```
firmware/cogniseq/cogniseq.ino   Arduino sketch (C++)
cogniseq/protocol.py             parses serial events into session and press records
cogniseq/logger.py               live serial logger and replay of saved logs
cogniseq/analyze.py              baseline comparison, time-of-day analysis, figure and report
cogniseq/simulate.py             generates a simulated raw log for demos and tests
data/sample/                     pilot data recorded with firmware v1
docs/hardware.md                 parts list and wiring
docs/images/                     figures used in this README
tests/                           pytest suite
legacy/v1/                       original v1 scripts, sketch, and figures
```

## Setup

### Hardware

Build the circuit described in [docs/hardware.md](docs/hardware.md). Then open `firmware/cogniseq/cogniseq.ino` in the Arduino IDE and upload it to an Arduino Uno.

### Software

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

### Record sessions

```bash
# The port is detected automatically. Pass --port if needed, e.g. /dev/cu.usbmodemXXXX
python -m cogniseq.logger --participant P01 --condition baseline
python -m cogniseq.logger --participant P01 --condition POD1-pm
```

Use de-identified codes for `--participant`, never names or medical record numbers.

### Analyse

```bash
python -m cogniseq.analyze --participant P01 --out reports/P01
```

This writes `cogniseq_summary.png` and `report.md` to the output folder. The report includes a per-block table and a change-from-baseline table.

### Run the demo without hardware

```bash
python -m cogniseq.simulate --out data/demo/raw/SIM01.log
python -m cogniseq.logger --replay data/demo/raw/SIM01.log --participant SIM01 --data-dir data/demo
python -m cogniseq.analyze --sessions data/demo/sessions.csv --out reports/demo
```

### Run the tests

```bash
pytest
```

## Data

**`sessions.csv`** has one row per game. Its main columns are `session_id`, `participant`, `condition`, `started_at`, `hour`, `score` (span), `duration_s`, the press counts (`presses`, `correct_presses`, `wrong_presses`, `timeouts`, `retries_used`), the latency statistics (`mean_latency_ms`, `median_latency_ms`, `sd_latency_ms`, `cv_latency`), and `firmware`.

**`presses.csv`** has one row per button press: `session_id`, `participant`, `level`, `step`, `button`, `correct`, `latency_ms`, `retry_attempt`.

### Pilot data

`data/sample/pilot_sessions_2025-11-23_v1.csv` contains 46 games from development testing on one day, recorded with the first firmware version. Span ranged from 0 to 23. Seven games ended at 0, mostly false starts.

![Pilot data: span per session and by hour](docs/images/pilot_v1_span.png)

The v1 logger measured "reaction time" on the computer, starting from the beginning of each level. That number included sequence playback and earlier presses, so the analysis leaves it out. Firmware v2 times each press on the Arduino.

## Limitations

- The scoring thresholds haven't been validated. Agreement with CAM or 4AT and test-retest reliability haven't been measured.
- Tremor, arthritis, poor vision or hearing, sedation, and unfamiliarity with games can all affect scores.
- Span improves with practice, so collect a few familiarisation games before a baseline.
- The pilot data comes from development testing, not patients.
- Any use with patients requires research ethics approval, informed consent, and hardware that meets infection-control requirements.

## License

MIT. See [LICENSE](LICENSE).

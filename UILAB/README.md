# UI Usability Testing Micro App

This is a terminal prototype for a usability test panel. It provides 3 UI implementations:

1. `minimal` - only confirms the user entered a new space.
2. `guided` - shows available commands in each space.
3. `tutorial` - gives a short game tutorial, then behaves like guided mode.

The app logs every command and key interaction so you can compare user performance across the three implementations.

## Requirements

- Windows, macOS, or Linux
- Python 3.9+

## Run

From the `UILAB` folder:

```bash
python ui_test_app.py --mode minimal --participant-id P01
python ui_test_app.py --mode guided --participant-id P01
python ui_test_app.py --mode tutorial --participant-id P01
```

Windows shortcut:

```bat
run_test_windows.bat minimal P01
```

## What gets logged

Logs are written to `logs/`:

- `logs/<participant>_<mode>_<timestamp>.json` (full event timeline)
- `logs/session_summary.csv` (one row per session)

Captured metrics:

- commands used
- invalid commands
- completed tasks and completion rate
- event count

## Suggested panel tasks

Ask each user to do the same four tasks in each mode:

1. Enter battle.
2. Spectate one battle.
3. Open card collection.
4. Open AI settings.

Then ask them to quit.

## Sending to a test panel

### 1) Package

Create a zip that contains:

- `ui_test_app.py`
- `run_test_windows.bat`
- this `README.md`

### 2) Participant instructions (copy/paste)

1. Install Python 3 (if not already installed).
2. Unzip the folder.
3. Open terminal in that folder.
4. Run:
   - `python ui_test_app.py --mode minimal --participant-id <YOUR_ID>`
   - `python ui_test_app.py --mode guided --participant-id <YOUR_ID>`
   - `python ui_test_app.py --mode tutorial --participant-id <YOUR_ID>`
5. Complete the same tasks in each run.
6. Send back the `logs/` folder.

### 3) Good study practice

- Randomize mode order per participant to reduce learning bias.
- Keep the room quiet and ask participant to think aloud.
- Record audio/video if consented.
- Use one participant ID format, for example `P01`, `P02`, etc.

### 4) Analyze quickly

Use `logs/session_summary.csv` to compare:

- lower invalid commands = better clarity
- fewer commands for same tasks = better efficiency
- higher completion rate = better usability

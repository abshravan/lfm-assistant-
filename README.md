# Desk robot

An offline voice robot for a Raspberry Pi 5. You speak, it replies aloud, and a
web page shows Mochi, an animated 3D companion, and a live transcript.

**Status:** All 7 phases are built: two engines for real conversations, a benchmark, and installation on a Raspberry Pi.

## Set up

Needs Python 3.11 or newer. On Linux and the Pi, also install PortAudio
(macOS and Windows get it with the Python packages):

```bash
sudo apt install libportaudio2
```

```bash
python3 -m venv .venv
```
```bash
.venv/bin/pip install -r requirements.txt
```

Download llama.cpp and the models (2.5 GB). This is the only step that needs the
internet:

```bash
.venv/bin/python scripts/download_models.py
```

On Windows, use `.venv\Scripts\` in place of `.venv/bin/`.

## Run

```bash
.venv/bin/python -m robot
```

Open <http://127.0.0.1:8000>. Stop with Ctrl+C. All settings are in `config.toml`.

## Mochi

Mochi shows what the robot is doing: it leans in to listen, thinks, and moves its mouth
with the loudness of the voice. Between conversations it plays, follows your finger or
mouse, reacts to taps on its head and belly, and falls asleep after three minutes. Talk
or tap to wake it.

The microphone button shows whether the robot can hear you: teal is ready, yellow is
listening, and grey means it doesn't listen while it thinks and speaks. Tap it to switch
the microphone off (red) and on again. Off closes the microphone itself and drops a
sentence you were in the middle of; a reply that has started still finishes. After a
restart the microphone is on again.

Without a graphics chip, a simple 2D Mochi that stands still is shown instead. Add `?2d`
to the address to see it.

| File in `web/` | What it does |
|---|---|
| `mochi/poses.js` | The poses, expressions and movements |
| `mochi/animator.js` | Moves smoothly between them; blinking, breathing, looking around |
| `mochi/model.js`, `mochi/stage.js` | The 3D shapes; camera, light and drawing |
| `mochi/fallback.js` | The 2D Mochi |
| `companion.js` | Links the robot's states and your touch to the animations |

## Engines

Choose one with `robot.engine` in `config.toml`.

| Engine | What it does |
|---|---|
| `pipeline` | Moonshine turns speech into text, LFM3-1.7B writes the reply, Piper speaks it |
| `lfm_audio` | LFM3-Audio-2B hears the question and speaks the reply by itself; Moonshine only writes down your words |
| `mock` | Plays back what it heard, for testing the mic and speaker without models |

The pipeline and the transcript need Windows, Linux, or macOS 15 or newer on Apple Silicon.

## Raspberry Pi

You need a Raspberry Pi 5 with 8 GB, the 64-bit Raspberry Pi OS **with desktop**, based on
Debian 13 (Trixie), and 5 GB of free disk space. Copy or clone the project to the Pi, then:

```bash
deploy/install.sh
```

This installs everything, starts the robot, and shows its face on the screen after every
boot. It turns on automatic login and turns off screen blanking. Use `--no-kiosk` for a Pi
without a screen, and `--remove` to undo it. Run it again after an update.

| To | Run |
|---|---|
| See what the robot does | `journalctl --user -u desk-robot -f` |
| Restart it, for example after changing `config.toml` | `systemctl --user restart desk-robot` |
| Stop it until the next boot | `systemctl --user stop desk-robot` |
| Close the face to use the desktop | `systemctl --user stop desk-robot-kiosk` |
| Open it again | `systemctl --user start desk-robot-kiosk` |

## Benchmark

Stop the robot first (on the Pi: `systemctl --user stop desk-robot`), then:

```bash
.venv/bin/python -m robot.benchmark
```

It asks both engines the same spoken questions and prints how long the first sound
takes and how fast speech is made. It needs no mic or speaker. Add `--runs 3` for
steadier numbers.

## Audio devices

The robot uses the system's default mic and speaker. To choose others, list them
and put part of the name in `config.toml`:

```bash
.venv/bin/python -m sounddevice
```

On Linux, pick `pulse`, `pipewire` or `default` rather than a `hw:` device. Those
convert sample rates, and many USB devices don't support 16000 Hz themselves.

If the robot never reacts on macOS, allow the terminal to use the microphone in
System Settings, Privacy & Security.

## Test

```bash
.venv/bin/python -m unittest
```

## Demo mode

Open <http://127.0.0.1:8000/?demo>, or open `web/index.html` directly, which
needs no backend.

| Control | Effect |
|---|---|
| `?demo` in the address, or key `0` | Cycle through all states |
| `?demo=listening` (or any state) | Hold that state |
| `?demo=dancing` | Hold any animation from `web/mochi/poses.js` |
| Keys `1` to `5` | Hold idle, listening, thinking, speaking, error |

## Messages to the UI

```
{"type":"state","value":"idle|listening|thinking|speaking|error"}
{"type":"user_text","text":"...","final":true}
{"type":"bot_text","text":"...","final":false}
{"type":"mouth","level":0.0}
{"type":"mute","value":false}
```

The UI can send one message, `{"type":"mute","value":true}`, to switch the microphone
off or on. The backend answers every UI with the same message once it is done.

`text` is always the full text of the line so far, not just the new part. The UI
replaces the line until a message with `"final": true` closes it.

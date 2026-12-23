# Desk robot

An offline voice robot for a Raspberry Pi 5. You speak, it replies aloud, and a
web page shows its face and a live transcript.

**Status:** Phase 6 of 8, two engines for real conversations and a benchmark to compare them.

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

## Engines

Choose one with `robot.engine` in `config.toml`.

| Engine | What it does |
|---|---|
| `pipeline` | Moonshine turns speech into text, LFM3-1.7B writes the reply, Piper speaks it |
| `lfm_audio` | LFM3-Audio-2B hears the question and speaks the reply by itself; Moonshine only writes down your words |
| `mock` | Plays back what it heard, for testing the mic and speaker without models |

The pipeline and the transcript need Windows, Linux, or macOS 15 or newer on Apple Silicon.

## Benchmark

Stop the robot first, then:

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
| Keys `1` to `5` | Hold idle, listening, thinking, speaking, error |

## Messages to the UI

```
{"type":"state","value":"idle|listening|thinking|speaking|error"}
{"type":"user_text","text":"...","final":true}
{"type":"bot_text","text":"...","final":false}
{"type":"mouth","level":0.0}
```

`text` is always the full text of the line so far, not just the new part. The UI
replaces the line until a message with `"final": true` closes it.

# Desk robot

An offline voice robot for a Raspberry Pi 5. You speak, it replies aloud, and a
web page shows its face and a live transcript.

**Status:** Phase 2 of 8, the backend with a mock engine. There is no real
microphone or sound yet: the robot pretends to hear a question every few seconds.

## Set up

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
```
```bash
.venv/bin/pip install -r requirements.txt
```

On Windows, use `.venv\Scripts\` in place of `.venv/bin/`.

## Run

```bash
.venv/bin/python -m robot
```

Open <http://127.0.0.1:8000>. Stop with Ctrl+C. All settings are in `config.toml`.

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

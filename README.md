# Desk robot

An offline voice robot for a Raspberry Pi 5. You speak, it replies aloud, and a
web page shows its face and a live transcript.

**Status:** Phase 1 of 8, the UI with demo mode. There is no backend yet.

## Run the UI

```bash
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

Open <http://127.0.0.1:8000>. Opening `web/index.html` directly also works.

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

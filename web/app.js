// Entry point. Every message, from the backend or the demo, goes through
// handleMessage().

const STATES = ["idle", "listening", "thinking", "speaking", "error"];

function handleMessage(msg) {
  if (msg.type === "state" && STATES.includes(msg.value)) {
    // A failed turn can leave a line open. A new turn must not overwrite it.
    if (msg.value === "idle" || msg.value === "listening") closeOpenLines();
    showState(msg.value);
  } else if (msg.type === "user_text") showText("user", msg.text, msg.final);
  else if (msg.type === "bot_text") showText("bot", msg.text, msg.final);
  else if (msg.type === "mouth") setMouth(msg.level);
  else if (msg.type === "mute") showMuted(msg.value);
  else console.warn("Ignored message", msg);
}

// ?demo cycles through the states, ?demo=speaking holds one. In both, keys
// 1 to 5 hold a state and 0 goes back to the cycle. ?demo=dancing holds any
// other animation from mochi/poses.js.
function runDemo(wanted) {
  onMicTap((muted) => handleMessage({ type: "mute", value: muted }));
  if (wanted in ANIMATIONS && !STATES.includes(wanted)) holdAnimation(wanted);
  else startDemo(handleMessage, STATES.includes(wanted) ? wanted : null);
  window.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key === "0") startDemo(handleMessage);
    else if (event.key >= "1" && event.key <= "5") startDemo(handleMessage, STATES[event.key - 1]);
  });
}

const params = new URLSearchParams(location.search);

// ?kiosk is for the touchscreen: no mouse pointer and no long-press menu.
if (params.has("kiosk")) {
  document.body.classList.add("kiosk");
  window.addEventListener("contextmenu", (event) => event.preventDefault());
}

if (params.has("demo") || location.protocol === "file:") {
  runDemo(params.get("demo"));
} else {
  // The button changes when the backend confirms it.
  onMicTap((muted) => sendMessage({ type: "mute", value: muted }));
  connect(handleMessage, () => showState("error", "Not connected. Trying again."));
}

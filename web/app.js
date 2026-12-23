// Entry point. Every message, from the demo now and from the WebSocket in
// Phase 2, goes through handleMessage().

const STATES = ["idle", "listening", "thinking", "speaking", "error"];

function handleMessage(msg) {
  if (msg.type === "state" && STATES.includes(msg.value)) showState(msg.value);
  else if (msg.type === "user_text") showText("user", msg.text, msg.final);
  else if (msg.type === "bot_text") showText("bot", msg.text, msg.final);
  else if (msg.type === "mouth") setMouth(msg.level);
  else console.warn("Ignored message", msg);
}

// ?demo cycles, ?demo=speaking holds one state. Phase 1 has no backend, so
// the demo also runs without the parameter.
const wanted = new URLSearchParams(location.search).get("demo");
startDemo(handleMessage, STATES.includes(wanted) ? wanted : null);

// Keys 1 to 5 hold a state, 0 goes back to the cycle.
window.addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "0") startDemo(handleMessage);
  else if (event.key >= "1" && event.key <= "5") startDemo(handleMessage, STATES[event.key - 1]);
});

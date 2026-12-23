// Mochi's behaviour: which animation belongs to the robot's state, and how it
// reacts to touch. showState(state, statusText) and setMouth(level) are called
// with the backend's messages.
//
// Playful things only happen while the robot is idle, so they never get in the
// way of a conversation. They make no sound: the robot would hear itself.

const STATUS_TEXT = {
  idle: "I'm ready!",
  listening: "I'm listening",
  thinking: "Let me think",
  speaking: "I'm talking",
  error: "Oops! Give me a moment",
};
const STATE_ANIMATION = {
  idle: "idle", listening: "listening", thinking: "thinking", speaking: "speaking", error: "confused",
};
const MUTED_TEXT = "My ears are off. Tap the microphone!";
const SLEEPY_TEXT = { false: "Zzz… talk or tap to wake me", true: "Zzz… tap to wake me" };

const SLEEP_AFTER_MS = 3 * 60 * 1000;
const PLAY_EVERY_MS = [14000, 32000];
const FOLLOW_MS = 3000; // how long the eyes stay on the last touch

const stageEl = document.getElementById("stage");
const statusEl = document.getElementById("status");
const micEl = document.getElementById("mic");

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const animator = createAnimator({ reducedMotion: reducedMotion.matches });
let view = null;             // the 3D stage or the 2D fallback

let robotState = null;       // null until the first message
let muted = false;
let statusText = "Hello!";
let asleep = false;
let greeted = false;
let held = false;            // the demo shows one animation
let sleepTimer, playTimer, followTimer, settleTimer;

const canPlay = () => robotState === "idle" && !held;

/* ---------- Showing ---------- */

function showView() {
  const no3D = new URLSearchParams(location.search).has("2d");
  const handlers = { onTap: touchMochi, onLost: showFallback };
  try {
    if (no3D) throw new Error("switched off with ?2d");
    view = createStage(stageEl, animator, handlers);
  } catch (error) {
    console.info("Showing the 2D Mochi:", error.message);
    stageEl.querySelector("canvas")?.remove();
    view = createFallback(stageEl, animator, handlers);
  }
}

// The browser took the graphics chip away, for example after a driver crash.
function showFallback() {
  view.dispose();
  view = createFallback(stageEl, animator, { onTap: touchMochi });
}

function act(name, seconds) {
  animator.play(name, seconds);
  view.refresh();
  // The 2D Mochi has no frame loop that ends the animation.
  clearTimeout(settleTimer);
  settleTimer = setTimeout(() => {
    if (animator.playing === name) animator.setState(asleep ? "sleeping" : STATE_ANIMATION[robotState] ?? "idle");
    view.refresh();
  }, seconds * 1000 + 100);
}

// text: only for the demo. Otherwise it follows from everything above.
function showStatus(text) {
  const wanted = text ?? (asleep ? SLEEPY_TEXT[muted] : muted && robotState === "idle" ? MUTED_TEXT : statusText);
  if (statusEl.textContent !== wanted) statusEl.textContent = wanted;
}

/* ---------- The robot's state ---------- */

function showState(state, text = STATUS_TEXT[state]) {
  statusText = text;
  if (state === robotState) {
    showStatus();
    return;
  }
  robotState = state;
  held = false;
  asleep = false;
  delete document.body.dataset.asleep;
  document.body.dataset.state = state;
  showStatus();
  animator.setMouth(0);
  animator.lookAt(null);
  animator.setState(STATE_ANIMATION[state]);
  view.refresh();
  if (state === "idle" && !greeted) {
    greeted = true;
    act("waving", 3);
  }
  restartIdleTimers();
}

function setMouth(level) {
  animator.setMouth(robotState === "speaking" ? level : 0);
  view.refresh();
}

// The backend switched the mic off or on.
function showMuted(value) {
  const changed = value !== muted;
  muted = value;
  document.body.toggleAttribute("data-muted", muted);
  micEl.setAttribute("aria-pressed", muted);
  showStatus();
  if (changed && canPlay() && !asleep) act(muted ? "winking" : "excited", 1.6);
}

// handler(muted) is called with what the person wants.
function onMicTap(handler) {
  micEl.addEventListener("click", () => handler(!muted));
}

// For the demo: stay in any animation from poses.js.
function holdAnimation(name) {
  showState("idle");
  held = true;
  restartIdleTimers();
  clearTimeout(settleTimer);
  showStatus(name[0].toUpperCase() + name.slice(1));
  animator.setState(name);
  view.refresh();
}

/* ---------- Idle life ---------- */

function restartIdleTimers() {
  clearTimeout(sleepTimer);
  clearTimeout(playTimer);
  if (!canPlay()) return;
  sleepTimer = setTimeout(fallAsleep, SLEEP_AFTER_MS);
  schedulePlay();
}

function schedulePlay() {
  playTimer = setTimeout(() => {
    const [name, seconds] = [["happy", 2.5], ["winking", 1.8], ["dancing", 4.5], ["waving", 2.5], ["excited", 2.2]][
      Math.floor(Math.random() * 5)];
    if (animator.playing === "idle") act(name, seconds);
    schedulePlay();
  }, randomBetween(...PLAY_EVERY_MS));
}

function fallAsleep() {
  clearTimeout(playTimer);
  asleep = true;
  document.body.dataset.asleep = "";
  animator.setState("sleeping");
  showStatus();
  view.refresh();
}

// Any touch counts as company. Returns true if it woke Mochi up.
function wakeUp() {
  delete document.body.dataset.asleep;
  const wasAsleep = asleep;
  asleep = false;
  restartIdleTimers();
  if (!wasAsleep) return false;
  animator.setState("idle");
  act("surprised", 1.2);
  showStatus();
  return true;
}

/* ---------- Touch ---------- */

const REACTIONS = {
  belly: ["laughing", 2.4],
  head: ["surprised", 1.4],
  body: ["happy", 2],
};
let taps = 0, lastTap = 0;
let justWoke = false; // the tap that wakes Mochi does nothing else

function touchMochi(part) {
  animator.nudge(1);
  if (!canPlay() || justWoke) return;
  taps = Date.now() - lastTap < 1200 ? taps + 1 : 1;
  lastTap = Date.now();
  // Lots of quick taps are a party.
  if (taps >= 4) {
    taps = 0;
    act("celebrating", 3.5);
  } else {
    act(...REACTIONS[part]);
  }
}

function follow(event) {
  if (!canPlay() || asleep) return;
  const box = stageEl.getBoundingClientRect();
  const reach = Math.min(box.width, box.height) / 2;
  const clamp = (value) => Math.max(-1, Math.min(1, value));
  // The eyes are a little above the middle.
  animator.lookAt(clamp((event.clientX - box.left - box.width / 2) / reach),
                  clamp((box.top + box.height * 0.42 - event.clientY) / reach));
  clearTimeout(followTimer);
  followTimer = setTimeout(() => animator.lookAt(null), FOLLOW_MS);
}

window.addEventListener("pointermove", (event) => {
  if (asleep) wakeUp();
  follow(event);
});
window.addEventListener("pointerdown", (event) => {
  justWoke = wakeUp();
  follow(event);
});
window.addEventListener("keydown", wakeUp);

reducedMotion.addEventListener("change", () => animator.setReducedMotion(reducedMotion.matches));
// Give the graphics memory back, unless the browser may show this page again.
window.addEventListener("pagehide", (event) => { if (!event.persisted) view.dispose(); });

showView();

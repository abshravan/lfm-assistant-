// The robot's face: showState(state, statusText) and setMouth(level).
// Movement comes from occasional timers plus CSS transitions, so nothing is
// drawn between glances and the CPU stays quiet.

const STATUS_TEXT = {
  idle: "Ready",
  listening: "Listening",
  thinking: "Thinking",
  speaking: "Speaking",
  error: "Something went wrong. Recovering.",
};

const eyesEl = document.getElementById("eyes");
const blinkEls = document.querySelectorAll(".blink");
const pupilEls = document.querySelectorAll(".pupil");
const mouthEl = document.getElementById("mouth");
const statusEl = document.getElementById("status");

let faceState = "idle";
let gazeTimer;

const between = (min, max) => min + Math.random() * (max - min);

// x and y run from -1 to 1. The pupils move further than the eyes.
function look(x, y, ms) {
  const move = (el, dx, dy) => {
    el.style.transitionDuration = `${ms}ms`;
    el.style.transform = `translate(calc(${x * dx} * var(--u)), calc(${y * dy} * var(--u)))`;
  };
  move(eyesEl, 3, 2);
  pupilEls.forEach((el) => move(el, 2.6, 4));
}

// Move the eyes once for the current state, then schedule the next move.
function moveGaze() {
  clearTimeout(gazeTimer);
  let wait;
  if (faceState === "idle") {
    if (Math.random() < 0.4) look(0, 0, 300);
    else look(between(-1, 1), between(-0.5, 0.5), 300);
    wait = between(1200, 3500);
  } else if (faceState === "thinking") {
    // Up and slowly from side to side.
    look(Math.random() < 0.5 ? -0.7 : 0.7, -1, 900);
    wait = between(1400, 2400);
  } else {
    // Listening, speaking and error: look straight at the person.
    look(0, faceState === "error" ? 0.4 : 0, 250);
    return;
  }
  gazeTimer = setTimeout(moveGaze, wait);
}

function blink() {
  if (faceState !== "error") {
    for (const el of blinkEls) {
      el.animate(
        [{ transform: "scaleY(1)" }, { transform: "scaleY(0.06)" }, { transform: "scaleY(1)" }],
        { duration: 180, easing: "ease-in-out" },
      );
    }
  }
  setTimeout(blink, between(2200, 6000));
}

function showState(state, statusText = STATUS_TEXT[state]) {
  statusEl.textContent = statusText;
  if (state === faceState) return;
  faceState = state;
  document.body.dataset.state = state;
  setMouth(0);
  moveGaze();
}

function setMouth(level) {
  const open = faceState === "speaking" ? Math.min(1, Math.max(0, level)) : 0;
  mouthEl.style.transform = `scale(${1 - 0.2 * open}, ${0.12 + 0.88 * open})`;
}

moveGaze();
setTimeout(blink, 1500);

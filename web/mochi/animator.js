// The animation controller. It moves every value of the pose with a spring, so
// changing from any animation to any other is smooth, and adds the small
// movements that make Mochi look alive. It knows nothing about drawing.
//
//   setState(name)        the animation to stay in
//   play(name, seconds)   a short one on top, then back to the state
//   setMouth(level)       loudness of the voice, 0 to 1
//   lookAt(x, y)          follow something, -1 to 1; lookAt(null) looks around freely
//   nudge(strength)       wobble the antenna
//   update(seconds)       move on, and return the pose to draw
//   settle()              jump to the end of all movement (for the 2D Mochi)

const SPRING = { stiffness: 150, damping: 18 };
const MOUTH_SPRING = { stiffness: 1100, damping: 60 };
const LOOK_SPRING = { stiffness: 260, damping: 30 };
const EYELID_SECONDS = 0.09;
const MAX_STEP = 1 / 60;

const randomBetween = (min, max) => min + Math.random() * (max - min);

function createAnimator({ reducedMotion = false } = {}) {
  const pose = { ...REST, antenna: 0, breath: 0, eyesOpen: 1, eyes: "open" };
  const speed = Object.fromEntries(Object.keys(REST).map((key) => [key, 0]));
  let state = "idle";
  let short = null;              // { name, left }
  let calm = reducedMotion;
  let clock = 0;                 // seconds since the start
  let started = 0;               // when the current animation started
  let voice = 0;
  let follow = null;             // { x, y }
  let glance = { x: 0, y: 0 }, nextGlance = 1;
  let nextBlink = 2, eyelids = 0; // eyelids: seconds since they started closing, 0 is at rest
  let antennaSpeed = 0;

  const current = () => (short ? short.name : state);
  const animation = () => ANIMATIONS[current()];

  function restart(change) {
    const before = current();
    change();
    if (current() !== before) started = clock;
  }

  // Where every value wants to be right now.
  function target() {
    const { pose: wanted, motion, gaze } = animation();
    const goal = { ...REST, ...wanted };
    if (gaze !== false) {
      const { x, y } = follow ?? glance;
      goal.lookX = x;
      goal.lookY = y;
      goal.headYaw += x * 0.16;
      goal.headPitch -= y * 0.07;
    }
    if (motion && !calm) motion(goal, clock - started);
    if (current() === "speaking") goal.mouthOpen += voice * 0.27;
    return goal;
  }

  function moveSprings(goal, dt) {
    for (const key in REST) {
      const spring = key.startsWith("mouth") ? MOUTH_SPRING : key.startsWith("look") ? LOOK_SPRING : SPRING;
      speed[key] += ((goal[key] - pose[key]) * spring.stiffness - speed[key] * spring.damping) * dt;
      pose[key] += speed[key] * dt;
    }
    // The antenna is loose: it lags behind the head and swings back.
    const push = -speed.headRoll * 9 - speed.bodyRoll * 9 + speed.bodyY * 5;
    antennaSpeed += (push - pose.antenna * 130 - antennaSpeed * 5) * dt;
    pose.antenna += antennaSpeed * dt;
  }

  function moveEyes(dt) {
    if (clock > nextGlance) {
      glance = Math.random() < 0.4 ? { x: 0, y: 0 } : { x: randomBetween(-0.9, 0.9), y: randomBetween(-0.4, 0.7) };
      nextGlance = clock + randomBetween(1.2, 3.8);
    }
    const eyes = animation().eyes ?? "open";
    // New eyes appear while the lids are closed, so they never pop.
    if (!eyelids && (eyes !== pose.eyes || (eyes === "open" && clock > nextBlink))) eyelids = dt;
    if (!eyelids) return;
    eyelids += dt;
    if (eyelids >= EYELID_SECONDS) pose.eyes = eyes;
    pose.eyesOpen = Math.max(0.05, Math.abs(1 - eyelids / EYELID_SECONDS));
    if (eyelids >= EYELID_SECONDS * 2) {
      pose.eyesOpen = 1;
      eyelids = 0;
      nextBlink = clock + (Math.random() < 0.15 ? 0.15 : randomBetween(2, 6));
    }
  }

  return {
    setState(name) { restart(() => { state = name; short = null; }); },
    play(name, seconds) { restart(() => { short = { name, left: seconds }; }); },
    setMouth(level) { voice = Math.min(1, Math.max(0, level)); },
    lookAt(x, y) { follow = x === null ? null : { x, y }; },
    nudge(strength = 1) { if (!calm) antennaSpeed += 5 * strength; },
    setReducedMotion(value) { calm = value; },
    get playing() { return current(); },

    update(seconds) {
      // Small steps keep the springs stable, also after a slow frame.
      let left = Math.min(seconds, 0.1);
      while (left > 0) {
        const dt = Math.min(left, MAX_STEP);
        left -= dt;
        clock += dt;
        if (short && (short.left -= dt) <= 0) restart(() => { short = null; });
        moveSprings(target(), dt);
        moveEyes(dt);
      }
      pose.breath = calm ? 0 : Math.sin(clock * 1.9);
      return pose;
    },

    settle() {
      Object.assign(pose, target(), { antenna: 0, breath: 0, eyesOpen: 1, eyes: animation().eyes ?? "open" });
      return pose;
    },
  };
}

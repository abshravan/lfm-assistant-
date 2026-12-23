// What Mochi looks like in each animation. Only data and small motion
// functions: animator.js plays them, and model.js or fallback.js draws them.
//
// Sizes are in Mochi units: the feet stand on y = 0 and the head is 3 wide.
// "R" is the right side of the screen. Angles are in radians.

const REST = {
  bodyY: 0, bodyRoll: 0, squash: 0,
  headYaw: 0, headPitch: 0, headRoll: 0,
  // The direction in which each arm points, from its shoulder.
  armLx: -0.75, armLy: -0.65, armLz: 0.15,
  armRx: 0.75, armRy: -0.65, armRz: 0.15,
  footL: 0, footR: 0,             // 1 is a full kick
  lookX: 0, lookY: 0,             // -1 to 1
  eyeSize: 1, lid: 0, brow: 0,    // lid: how far sad eyelids hang down, 0 to 1
  mouthWidth: 0.19, mouthOpen: 0.17, mouthSmile: 0.4, mouthRound: 0,
  sparkL: 0, sparkR: 0, question: 0,
};

const beat = (t, perSecond) => Math.sin(t * perSecond * Math.PI * 2);

// pose:   what differs from REST
// eyes:   "open", "happy", "sleep", "squint" or "wink"
// gaze:   false if the pose decides where the eyes look
// motion: called on every frame with a copy of the pose to change
const ANIMATIONS = {
  idle: { pose: {} },

  listening: {
    pose: { headRoll: -0.13, headYaw: 0.08, armRx: 0.85, armRy: 0.7, armRz: 0.9, eyeSize: 1.06,
            mouthWidth: 0.16, mouthOpen: 0.1, sparkR: 1 },
    gaze: false,
    motion(p, t) { p.headRoll += 0.025 * beat(t, 0.4); p.sparkR = 0.9 + 0.1 * beat(t, 1.2); },
  },

  thinking: {
    pose: { headRoll: 0.07, headPitch: -0.06, lookX: 0.55, lookY: 0.75, eyeSize: 1.04,
            armRx: -0.3, armRy: 0.42, armRz: 0.9, armLx: -0.5, armLy: -0.5, armLz: 0.6,
            mouthWidth: 0.09, mouthOpen: 0, mouthSmile: -0.8 },
    gaze: false,
    motion(p, t) {
      p.lookX *= beat(t, 0.13) >= 0 ? 1 : -1;
      p.headRoll += 0.035 * beat(t, 0.22);
      p.armRy += 0.05 * beat(t, 1.1);
    },
  },

  // animator.js opens the mouth with the loudness of the voice.
  speaking: {
    pose: { armRx: 0.95, armRy: 0.12, armRz: 0.35, mouthWidth: 0.17, mouthOpen: 0.03,
            mouthSmile: 0.25, mouthRound: 0.35, sparkR: 0 },
    gaze: false,
    motion(p, t) {
      p.armRy += 0.2 * beat(t, 0.55);
      p.armLy += 0.14 * beat(t, 0.4);
      p.headRoll = 0.045 * beat(t, 0.33);
      p.headYaw = 0.06 * beat(t, 0.21);
    },
  },

  happy: { pose: { mouthWidth: 0.21, mouthOpen: 0.2 }, eyes: "happy",
           motion(p, t) { p.headRoll = 0.07 * beat(t, 0.9); p.bodyY = 0.05 * Math.abs(beat(t, 0.9)); } },

  sad: {
    pose: { headPitch: 0.1, lookY: -0.6, lid: 0.8, armLx: -0.5, armLy: -0.9, armRx: 0.5, armRy: -0.9,
            mouthWidth: 0.11, mouthOpen: 0, mouthSmile: -0.9, squash: 0.02 },
    gaze: false,
    motion(p, t) { p.headRoll = 0.03 * beat(t, 0.2); },
  },

  confused: {
    pose: { headRoll: 0.17, lookX: 0.4, lookY: 0.4, brow: 1, question: 1,
            armRx: 0.25, armRy: 0.5, armRz: 0.75, mouthWidth: 0.13, mouthOpen: 0, mouthSmile: -0.8 },
    gaze: false,
    motion(p, t) { p.headRoll += 0.03 * beat(t, 0.3); p.question = 0.94 + 0.06 * beat(t, 0.7); },
  },

  surprised: {
    pose: { bodyY: 0.1, armLx: -1, armLy: 0.1, armRx: 1, armRy: 0.1, eyeSize: 1.13,
            mouthWidth: 0.1, mouthOpen: 0.13, mouthSmile: 0, mouthRound: 1, sparkR: 1 },
  },

  excited: {
    pose: { armLx: -0.85, armLy: 0.7, armLz: 0.95, armRx: 0.85, armRy: 0.7, armRz: 0.95, eyeSize: 1.06,
            mouthWidth: 0.24, mouthOpen: 0.27, sparkL: 1, sparkR: 1 },
    motion(p, t) {
      p.bodyY = 0.16 * Math.abs(beat(t, 1.1));
      p.armLy += 0.18 * beat(t, 2.2);
      p.armRy -= 0.18 * beat(t, 2.2);
    },
  },

  laughing: {
    pose: { headPitch: -0.08, armLx: -1, armLy: -0.05, armRx: 1, armRy: -0.05, eyeSize: 0.92,
            mouthWidth: 0.28, mouthOpen: 0.34, sparkR: 1 },
    eyes: "happy",
    motion(p, t) {
      p.bodyY = 0.05 * Math.abs(beat(t, 2.6));
      p.headRoll = 0.09 * beat(t, 0.8);
      p.mouthOpen += 0.05 * beat(t, 2.6);
    },
  },

  sleeping: {
    pose: { headPitch: 0.13, headRoll: 0.1, armLx: -0.5, armLy: -0.9, armRx: 0.5, armRy: -0.9,
            mouthWidth: 0.07, mouthOpen: 0.09, mouthSmile: 0, mouthRound: 1 },
    eyes: "sleep", gaze: false,
    motion(p, t) { p.squash = 0.025 * beat(t, 0.2); p.mouthOpen += 0.025 * beat(t, 0.2); },
  },

  waving: {
    pose: { headRoll: -0.1, armLx: -0.95, armLy: 0.65, armLz: 0.85, mouthWidth: 0.22, mouthOpen: 0.22, sparkL: 1 },
    motion(p, t) { p.armLx += 0.22 * beat(t, 1.8); p.armLy += 0.32 * beat(t, 1.8); },
  },

  dancing: {
    pose: { armLx: -0.95, armLy: 0, armRx: 0.95, armRy: 0, mouthWidth: 0.22, mouthOpen: 0.22 },
    eyes: "happy",
    motion(p, t) {
      const side = beat(t, 0.9);
      p.bodyRoll = 0.13 * side;
      p.headRoll = -0.17 * side;
      p.bodyY = 0.1 * Math.abs(side);
      p.armLy += 0.45 * side;
      p.armRy -= 0.45 * side;
      p.footR = Math.max(0, side);
      p.footL = Math.max(0, -side);
    },
  },

  celebrating: {
    pose: { armLx: -0.75, armLy: 0.8, armLz: 0.95, armRx: 0.75, armRy: 0.8, armRz: 0.95,
            mouthWidth: 0.23, mouthOpen: 0.25, sparkL: 1, sparkR: 1 },
    eyes: "squint",
    motion(p, t) {
      const jump = Math.max(0, beat(t, 1.2));
      p.bodyY = 0.42 * jump;
      p.footL = p.footR = 0.5 * jump;
      p.headRoll = 0.07 * beat(t, 0.6);
      p.sparkL = p.sparkR = 0.85 + 0.15 * beat(t, 2.4);
    },
  },

  winking: { pose: { headRoll: -0.1, armRx: 0.95, armRy: 0.35, mouthWidth: 0.21, mouthOpen: 0.2, sparkR: 1 },
             eyes: "wink" },
};

// The eye is cut off above this line. Sad eyes slope down to the outside.
// outward: the distance from the middle of the eye, away from the nose.
const eyelidY = (lid, outward) => 0.41 - lid * (0.3 + 0.45 * outward);

// The mouth as columns from left to right: the x position, the upper and lower
// lip, and the top of the tongue (which starts at the lower lip).
const MOUTH_COLUMNS = 28;

function mouthColumns({ mouthWidth: width, mouthOpen, mouthSmile: smile, mouthRound: round }) {
  const open = Math.max(0, mouthOpen);
  const columns = [];
  for (let i = 0; i <= MOUTH_COLUMNS; i++) {
    const t = -Math.cos((i / MOUTH_COLUMNS) * Math.PI); // -1 to 1, closer together at the corners
    const arch = Math.sqrt(Math.max(0, 1 - t * t));
    const line = smile * width * (0.8 * t * t - 0.4);
    const top = line + arch * (0.018 + round * open * 0.6);
    const bottom = line - arch * (0.018 + open * (1 - round * 0.4));
    const inTongue = 1 - (t / 0.85) ** 2;
    const tongue = inTongue > 0 ? -smile * width * 0.4 - open * (1 - round * 0.4) + open * 0.5 * Math.sqrt(inTongue) : bottom;
    columns.push({ x: width * t, top, bottom, tongue: Math.min(top, Math.max(bottom, tongue)) });
  }
  return columns;
}

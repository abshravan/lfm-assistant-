// Demo mode: sends the same messages the backend will send, with no backend.
// startDemo(send)           cycles through every state
// startDemo(send, "error")  holds one state

const DEMO_TURNS = [
  ["What can you do without the internet?",
   "Quite a lot. I listen, think and talk, all from this desk."],
  ["Will it be a busy day tomorrow?",
   "I can't see your calendar. Tell me your plans and we can talk them through."],
];

let demoRun = 0; // changing this number stops the demo that is running

function startDemo(send, hold = null) {
  const run = ++demoRun;

  // Waits, and ends this demo if another one has started meanwhile.
  const wait = (ms) => new Promise((resolve) => {
    setTimeout(() => { if (run === demoRun) resolve(); }, ms);
  });

  const state = (value) => send({ type: "state", value });

  // A rough speech envelope: syllables with short pauses between phrases.
  async function moveMouth(ms) {
    for (let t = 0; t < ms; t += 50) {
      const pause = t % 1500 > 1300;
      const syllable = Math.abs(Math.sin(t / 95));
      send({ type: "mouth", level: pause ? 0 : syllable * (0.5 + 0.5 * Math.random()) });
      await wait(50);
    }
    send({ type: "mouth", level: 0 });
  }

  async function playTurn(question, answer) {
    state("listening");
    await wait(700);
    const words = question.split(" ");
    for (let i = 1; i < words.length; i++) {
      send({ type: "user_text", text: words.slice(0, i).join(" "), final: false });
      await wait(260);
    }

    state("thinking");
    send({ type: "user_text", text: question, final: true });
    await wait(3000);

    state("speaking");
    const sentences = answer.match(/[^.!?]+[.!?]+/g);
    for (let i = 1; i <= sentences.length; i++) {
      const text = sentences.slice(0, i).join("").trim();
      send({ type: "bot_text", text, final: i === sentences.length });
      await moveMouth(sentences[i - 1].length * 65);
    }
  }

  async function cycle() {
    while (true) {
      for (const [question, answer] of DEMO_TURNS) {
        state("idle");
        await wait(5000);
        await playTurn(question, answer);
      }
      state("error");
      await wait(3000);
    }
  }

  async function holdState() {
    state(hold);
    while (hold === "speaking") await moveMouth(3000);
  }

  // Close lines that an interrupted demo left open.
  closeOpenLines();
  if (hold) holdState();
  else cycle();
}

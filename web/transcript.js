// The transcript: showText(who, text, final), where who is "user" or "bot".
// Each message carries the full text so far, so it replaces the open line.

const MAX_LINES = 60;
const RETURN_TO_LATEST_MS = 10000;

const transcriptEl = document.getElementById("transcript");
const openLines = { user: null, bot: null };
let readingBack = false; // true while someone has scrolled up
let returnTimer;

function scrollToLatest() {
  transcriptEl.scrollTop = transcriptEl.scrollHeight;
}

function showText(who, text, final) {
  let line = openLines[who];
  if (!line) {
    if (!text) return;
    line = document.createElement("p");
    line.className = `line ${who}`;
    transcriptEl.append(line);
    while (transcriptEl.children.length > MAX_LINES) transcriptEl.firstChild.remove();
  }
  line.textContent = text;
  openLines[who] = final ? null : line;
  if (!readingBack) scrollToLatest();
}

// The next message from either side starts a new line.
function closeOpenLines() {
  openLines.user = openLines.bot = null;
}

// Leave the view alone while someone reads older lines, then go back.
transcriptEl.addEventListener("scroll", () => {
  const { scrollHeight, scrollTop, clientHeight } = transcriptEl;
  readingBack = scrollHeight - scrollTop - clientHeight > 20;
  clearTimeout(returnTimer);
  if (readingBack) returnTimer = setTimeout(scrollToLatest, RETURN_TO_LATEST_MS);
});

window.addEventListener("resize", () => {
  if (!readingBack) scrollToLatest();
});

// The connection to the backend: connect() receives messages and sendMessage()
// sends one. It reconnects by itself, so the UI survives
// a backend restart.

const RETRY_MS = 1000;
let openSocket = null;

function connect(onMessage, onLost) {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${scheme}://${location.host}/ws`);
  socket.onmessage = (event) => onMessage(JSON.parse(event.data));
  socket.onopen = () => { openSocket = socket; };
  // Also runs when a connection attempt fails.
  socket.onclose = () => {
    openSocket = null;
    onLost();
    setTimeout(connect, RETRY_MS, onMessage, onLost);
  };
}

// Does nothing without a connection.
function sendMessage(msg) {
  openSocket?.send(JSON.stringify(msg));
}

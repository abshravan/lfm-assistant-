// The connection to the backend. It reconnects by itself, so the UI survives
// a backend restart.

const RETRY_MS = 1000;

function connect(onMessage, onLost) {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${scheme}://${location.host}/ws`);
  socket.onmessage = (event) => onMessage(JSON.parse(event.data));
  // Also runs when a connection attempt fails.
  socket.onclose = () => {
    onLost();
    setTimeout(connect, RETRY_MS, onMessage, onLost);
  };
}

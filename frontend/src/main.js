import { renderPicker, showJoinedToast } from "./components/picker.js";
import { renderRoom } from "./components/room.js";
import { connectWS } from "./ws.js";

const app = document.getElementById("app");
const state = {
  session: null,
  archetypes: {},
  onEvent: null,
};

async function init() {
  try {
    state.archetypes = await fetch("/archetypes").then((r) => r.json());
  } catch (e) {
    app.innerHTML = `<h1>backend unreachable</h1><p>start it with: <code>make dev</code></p>`;
    return;
  }
  renderPicker(app, state, (session) => {
    showJoinedToast(session);
    // After join, jump to room view so spectators / future players see what's happening
    setTimeout(() => renderRoom(app, state), 800);
  });
  connectWS((ev) => state.onEvent && state.onEvent(ev));
}

init();

// Spectator mode shortcut: append ?watch to URL to skip picker
if (location.search.includes("watch")) {
  setTimeout(() => renderRoom(app, state), 100);
}

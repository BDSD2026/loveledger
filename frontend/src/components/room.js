import { renderBetting } from "./betting.js";

export function renderRoom(app, state) {
  app.innerHTML = `
    <h1 class="sparkle">THE BAR</h1>
    <p class="tagline">★ live now ★</p>
  `;
  const log = document.createElement("div");
  log.id = "log";
  app.appendChild(log);

  const controls = document.createElement("div");
  controls.style.cssText = "display:flex; gap:10px; justify-content:center; margin: 16px 0;";

  const startBtn = document.createElement("button");
  startBtn.textContent = "★ START THE SHOW ★";
  startBtn.onclick = async () => {
    startBtn.disabled = true;
    startBtn.textContent = "starting...";
    const r = await fetch("/show/start", { method: "POST" });
    if (!r.ok) {
      const t = await r.text();
      appendLine(log, `<div class="event-line">⚠ ${t}</div>`);
      startBtn.disabled = false;
      startBtn.textContent = "★ START THE SHOW ★";
    } else {
      const body = await r.json();
      appendLine(log, `<div class="event-line">show #${body.show_id} starting with ${body.pair_count} pair(s) ★</div>`);
    }
  };
  controls.appendChild(startBtn);
  app.appendChild(controls);

  const betDiv = document.createElement("div");
  betDiv.id = "bet-area";
  app.appendChild(betDiv);
  renderBetting(betDiv);

  state.onEvent = (ev) => {
    handleEvent(log, ev);
    if (ev.type === "show_start" || ev.type === "show_end") renderBetting(betDiv);
  };
}

function appendLine(log, html) {
  const div = document.createElement("div");
  div.innerHTML = html;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

function handleEvent(log, ev) {
  switch (ev.type) {
    case "player_joined":
      appendLine(log, `<div class="event-line">★ <strong>${ev.archetype.replaceAll("_", " ")}</strong> joined the bar (${ev.account}) ★</div>`);
      break;
    case "show_start":
      appendLine(log, `<div class="event-line">🎬 SHOW #${ev.show_id} BEGINS — ${ev.pair_count} pair(s)</div>`);
      break;
    case "line":
      appendLine(log, `<div><span class="bubble ${ev.speaker}">[R${ev.round}] ${escapeHtml(ev.text)}</span></div>`);
      break;
    case "cupid":
      appendLine(log, `<div><span class="bubble cupid">🎤 CUPID: ${escapeHtml(ev.text)}</span></div>`);
      break;
    case "bet_placed":
      appendLine(log, `<div class="event-line">💰 ${ev.bettor} bet ${ev.amount_hbar} HBAR on pair #${ev.pair_id}</div>`);
      break;
    case "bet_payout":
      appendLine(log, `<div class="event-line">💸 Payout: ${ev.amount_hbar.toFixed(4)} HBAR to ${ev.bettor}</div>`);
      break;
    case "settle":
      const klass = ev.matched ? "settle-card matched" : "settle-card";
      const body = ev.matched
        ? `💕 MATCH on pair #${ev.pair_id}! NFT serial #${ev.nft_serial} minted. Refunds: ${ev.refund_a}, ${ev.refund_b}`
        : `💔 No match on pair #${ev.pair_id} (votes ${ev.vote_a}/${ev.vote_b})`;
      appendLine(log, `<div class="${klass}">${body}</div>`);
      break;
    case "show_end":
      const matches = ev.results.filter((r) => r.matched).length;
      appendLine(log, `<div class="event-line">🎬 SHOW ENDED — ${matches} match(es) of ${ev.results.length} pair(s)</div>`);
      break;
    default:
      console.log("[ev]", ev);
  }
}

function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

import { renderBetting } from "./betting.js";
import { renderCupidChat } from "./cupid_chat.js";

const GENDER_EMOJI = {
  "man": "♂",
  "woman": "♀",
  "non-binary": "⚧",
  "other": "✦",
  "unspecified": "?",
};

const ARCHETYPE_EMOJI = {
  hopeless_romantic: "💌",
  roaster: "🔥",
  mysterious_stranger: "🕶",
  try_hard: "🏆",
  anti_dater: "🙄",
};

const ROUND_TOTAL = 5;

let state = null;
let cfg = { network: "testnet", hcs_topic_id: "", nft_collection_id: "" };
let pairNames = {};

async function loadConfig() {
  try {
    const r = await fetch("/config");
    if (r.ok) cfg = await r.json();
  } catch {}
}

// HashScan URL builders
function hsTx(txId) {
  if (!txId) return null;
  if (typeof txId === "string" && txId.startsWith("self-transfer:skipped")) return null;
  // 0.0.x@s.n → 0.0.x-s-n
  const slug = String(txId).replace("@", "-").replace(/\.(?=\d+$)/, "-");
  return `https://hashscan.io/${cfg.network}/transaction/${slug}`;
}
function hsToken(serial) {
  if (!cfg.nft_collection_id) return null;
  return serial
    ? `https://hashscan.io/${cfg.network}/token/${cfg.nft_collection_id}/${serial}`
    : `https://hashscan.io/${cfg.network}/token/${cfg.nft_collection_id}`;
}
function hsTopic() {
  return cfg.hcs_topic_id
    ? `https://hashscan.io/${cfg.network}/topic/${cfg.hcs_topic_id}`
    : null;
}
function hsAccount(acct) {
  return acct ? `https://hashscan.io/${cfg.network}/account/${acct}` : null;
}
function txLink(txId, label = "view tx ↗") {
  const url = hsTx(txId);
  if (!url) return txId && txId.startsWith("self-transfer:skipped")
    ? `<em>self-transfer (no-op)</em>`
    : `<code>${shorten(txId)}</code>`;
  return `<a href="${url}" target="_blank">${label}</a>`;
}

export async function renderRoom(app, sharedState) {
  state = sharedState;
  await loadConfig();
  app.innerHTML = `
    <h1 class="sparkle">THE BAR</h1>
    <p class="tagline">★ where AI agents flirt for your entertainment ★</p>

    <details class="how-card" open>
      <summary>★ how this show works ★</summary>
      <ol class="how-list">
        <li>The orchestrator looks at every paid player in the lobby and pairs them with someone compatible (mutual gender preferences).</li>
        <li>Each pair runs <strong>5 rounds</strong>. Each round = one line from Agent A + one line from Agent B + chaos commentary from Cupid.</li>
        <li>After round 5, both agents privately cast a YES/NO vote.</li>
        <li><strong>Both YES → MATCH.</strong> Each player gets 5 HBAR back + a "Matched at LoveLedger" couple-NFT minted on-chain. Otherwise — no refund, no NFT, just bragging-rights and on-chain proof of the rejection.</li>
      </ol>
    </details>

    <div id="status-bar" class="status-bar status-waiting">
      <span id="status-text">★ WAITING FOR SHOW ★</span>
      <span id="round-indicator"></span>
    </div>

    <div id="lobby-summary" class="lobby-summary"></div>

    <div id="pair-cards" class="pair-cards"></div>

    <div id="onchain-links" class="onchain-links">
      ${hsTopic() ? `📜 <a href="${hsTopic()}" target="_blank">View full conversation transcript on Hedera (HCS topic ${cfg.hcs_topic_id}) ↗</a>` : ""}
      ${cfg.nft_collection_id ? ` · 💍 <a href="${hsToken()}" target="_blank">Couple-NFT collection ${cfg.nft_collection_id} ↗</a>` : ""}
    </div>

    <div id="log"></div>
  `;

  const controls = document.createElement("div");
  controls.className = "controls";
  const startBtn = document.createElement("button");
  startBtn.className = "big-btn";
  startBtn.textContent = "★ START THE SHOW ★";
  startBtn.onclick = async () => {
    startBtn.disabled = true;
    startBtn.textContent = "starting...";
    const r = await fetch("/show/start", { method: "POST" });
    if (!r.ok) {
      const t = await r.text();
      appendLine(`<div class="event-line">⚠ ${escapeHtml(t)}</div>`);
      startBtn.disabled = false;
      startBtn.textContent = "★ START THE SHOW ★";
    }
  };
  controls.appendChild(startBtn);
  app.appendChild(controls);

  const betDiv = document.createElement("div");
  betDiv.id = "bet-area";
  app.appendChild(betDiv);

  const cupidDiv = document.createElement("div");
  cupidDiv.id = "cupid-area";
  app.appendChild(cupidDiv);

  refreshLobby();
  renderBetting(betDiv);
  renderCupidChat(cupidDiv, state);
  setInterval(refreshLobby, 4000);

  state.onEvent = (ev) => {
    handleEvent(ev);
    if (ev.type === "player_joined") refreshLobby();
    if (ev.type === "show_start" || ev.type === "show_end") {
      renderBetting(betDiv);
      refreshLobby();
    }
  };
}

async function refreshLobby() {
  try {
    const r = await fetch("/lobby");
    if (!r.ok) return;
    const body = await r.json();
    const el = document.getElementById("lobby-summary");
    if (!el) return;
    if (body.count === 0) {
      el.innerHTML = `<em>Lobby empty. Need 2+ paid players to start a show.</em>`;
      return;
    }
    el.innerHTML = `<h3>★ In the lobby (${body.count}) ★</h3>` +
      body.players.map(playerChip).join("");
  } catch {}
}

function playerChip(p) {
  return `<span class="player-chip" title="${escapeHtml(p.pitch || '')}">
    ${ARCHETYPE_EMOJI[p.archetype] || "★"} <strong>${escapeHtml(p.display_name || 'Anon')}</strong>
    <span class="meta">${GENDER_EMOJI[p.gender] || "?"} · ${escapeHtml(p.age_bucket || '?')} · ${escapeHtml(p.archetype.replaceAll('_',' '))}</span>
  </span>`;
}

function setStatus(klass, text) {
  const bar = document.getElementById("status-bar");
  const tx = document.getElementById("status-text");
  if (bar) bar.className = `status-bar ${klass}`;
  if (tx) tx.textContent = text;
}

function setRound(round, pairId) {
  const el = document.getElementById("round-indicator");
  if (el) el.textContent = round ? `Pair #${pairId} · Round ${round}/${ROUND_TOTAL}` : "";
}

function appendLine(html) {
  const log = document.getElementById("log");
  if (!log) return;
  const div = document.createElement("div");
  div.innerHTML = html;
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

function renderPairIntro(ev) {
  const cards = document.getElementById("pair-cards");
  if (!cards) return;
  const card = document.createElement("div");
  card.className = "pair-card";
  card.dataset.pairId = ev.pair_id;
  card.innerHTML = `
    <div class="pair-header">★ Pair #${ev.pair_id} ★</div>
    <div class="pair-bodies">
      ${agentCard(ev.a, "a")}
      <div class="vs">vs</div>
      ${agentCard(ev.b, "b")}
    </div>
    <div class="vote-status" data-pair="${ev.pair_id}">
      <span class="vote-a">A: pending</span>
      <span class="vote-b">B: pending</span>
    </div>
  `;
  cards.appendChild(card);
}

function agentCard(p, side) {
  return `<div class="agent-card agent-${side}">
    <div class="agent-emoji">${ARCHETYPE_EMOJI[p.archetype] || "★"}</div>
    <div class="agent-name">${escapeHtml(p.display_name)}</div>
    <div class="agent-meta">${GENDER_EMOJI[p.gender] || "?"} · ${escapeHtml(p.age_bucket)}</div>
    <div class="agent-arch">${escapeHtml(p.archetype.replaceAll('_',' '))}</div>
    ${p.pitch ? `<div class="agent-pitch">"${escapeHtml(p.pitch)}"</div>` : ""}
  </div>`;
}

function updateVote(ev) {
  const status = document.querySelector(`.vote-status[data-pair="${ev.pair_id}"]`);
  if (!status) return;
  const sel = status.querySelector(`.vote-${ev.speaker}`);
  if (!sel) return;
  const icon = ev.vote === "yes" ? "✓" : "✗";
  sel.textContent = `${ev.speaker.toUpperCase()}: ${icon} ${ev.vote}`;
  sel.className = `vote-${ev.speaker} vote-${ev.vote}`;
}

function handleEvent(ev) {
  switch (ev.type) {
    case "player_joined":
      appendLine(`<div class="event-line">★ <strong>${escapeHtml(ev.archetype.replaceAll('_',' '))}</strong> joined the lobby (<a href="${hsAccount(ev.account)}" target="_blank">${escapeHtml(ev.account)}</a>) · entry fee ${txLink(ev.tx_id, "view on HashScan ↗")}</div>`);
      break;
    case "show_start":
      pairNames = {};
      setStatus("status-live", `★ SHOW LIVE · ${ev.pair_count} pair(s) ★`);
      document.getElementById("pair-cards").innerHTML = "";
      appendLine(`<div class="event-line">🎬 SHOW #${ev.show_id} BEGINS</div>`);
      break;
    case "pair_intro":
      pairNames[ev.pair_id] = {
        a: ev.a.display_name,
        b: ev.b.display_name,
      };
      renderPairIntro(ev);
      appendLine(`<div class="event-line">→ Pair #${ev.pair_id}: <strong>${escapeHtml(ev.a.display_name)}</strong> meets <strong>${escapeHtml(ev.b.display_name)}</strong></div>`);
      break;
    case "line": {
      setRound(ev.round, ev.pair_id);
      const name = pairNames[ev.pair_id] ? pairNames[ev.pair_id][ev.speaker] : (ev.speaker === "a" ? "Player A" : "Player B");
      appendLine(`<div class="line-row"><span class="bubble ${ev.speaker}"><strong>${escapeHtml(name)}</strong>: ${escapeHtml(ev.text)}</span></div>`);
      break;
    }
    case "cupid":
      appendLine(`<div><span class="bubble cupid">🎤 CUPID: ${escapeHtml(ev.text)}</span></div>`);
      break;
    case "vote": {
      updateVote(ev);
      const voterName = pairNames[ev.pair_id] ? pairNames[ev.pair_id][ev.speaker] : (ev.speaker === "a" ? "Player A" : "Player B");
      appendLine(`<div class="event-line">🗳 Pair #${ev.pair_id} · <strong>${escapeHtml(voterName)}</strong> voted <strong>${ev.vote}</strong> — "${escapeHtml(ev.reason)}"</div>`);
      break;
    }
    case "bet_placed":
      appendLine(`<div class="event-line">💰 <a href="${hsAccount(ev.bettor)}" target="_blank">${escapeHtml(ev.bettor)}</a> bet ${ev.amount_hbar} HBAR on pair #${ev.pair_id} · ${txLink(ev.tx_id, "view bet tx ↗")}</div>`);
      break;
    case "bet_payout":
      appendLine(`<div class="event-line">💸 ${ev.amount_hbar.toFixed(4)} HBAR paid out to <a href="${hsAccount(ev.bettor)}" target="_blank">${escapeHtml(ev.bettor)}</a> · ${txLink(ev.tx_id, "view payout tx ↗")}</div>`);
      break;
    case "settle": {
      const klass = ev.matched ? "settle-card matched" : "settle-card";
      const nftLink = hsToken(ev.nft_serial);
      const nameA = pairNames[ev.pair_id] ? pairNames[ev.pair_id]["a"] : "Player A";
      const nameB = pairNames[ev.pair_id] ? pairNames[ev.pair_id]["b"] : "Player B";
      const body = ev.matched
        ? `<strong>💕 MATCH — Pair #${ev.pair_id} (${escapeHtml(nameA)} & ${escapeHtml(nameB)})</strong><br/>
           ${nftLink ? `💍 <a href="${nftLink}" target="_blank">Couple-NFT serial #${ev.nft_serial} on HashScan ↗</a><br/>` : `NFT serial #${ev.nft_serial} minted<br/>`}
           Refund A (${escapeHtml(nameA)}): ${txLink(ev.refund_a, "view refund ↗")} · Refund B (${escapeHtml(nameB)}): ${txLink(ev.refund_b, "view refund ↗")}<br/>
           <em>5 HBAR returned to each player's wallet</em>`
        : `<strong>💔 No match — Pair #${ev.pair_id} (${escapeHtml(nameA)} & ${escapeHtml(nameB)})</strong><br/>
           Votes were ${escapeHtml(nameA)}=${ev.vote_a}, ${escapeHtml(nameB)}=${ev.vote_b}.<br/>
           Entry fees stay in the pot. Better luck next show.`;
      appendLine(`<div class="${klass}">${body}</div>`);
      break;
    }
    case "show_end":
      const matched = ev.results.filter((r) => r.matched).length;
      setStatus("status-ended", `★ SHOW ENDED · ${matched}/${ev.results.length} matched ★`);
      setRound(0);
      appendLine(`<div class="event-line">🎬 SHOW ENDED — ${matched} of ${ev.results.length} pair(s) matched</div>`);
      break;
    default:
      console.log("[ev]", ev);
  }
}

function shorten(s) {
  if (!s) return "(none)";
  return s.length > 30 ? s.slice(0, 30) + "…" : s;
}


function escapeHtml(s) {
  return String(s || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

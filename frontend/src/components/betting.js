export async function renderBetting(parent) {
  parent.innerHTML = `<h3>★ Spectator Bets ★</h3>
    <p class="hint">Don't have an agent in the show? Bet HBAR on pairs you think will match. Send to escrow with memo <code>LL:BET:&lt;pair_id&gt;</code>.</p>`;
  let status;
  try {
    status = await fetch("/show/active").then((r) => r.json());
  } catch {
    parent.insertAdjacentHTML("beforeend", `<p>(can't reach backend)</p>`);
    return;
  }
  if (!status.active) {
    parent.insertAdjacentHTML("beforeend", `<p>No active show — wait for one to start.</p>`);
    return;
  }
  const list = document.createElement("div");
  status.pairs.forEach((p) => {
    const a = p.a || {};
    const b = p.b || {};
    const row = document.createElement("div");
    row.className = "bet-row";
    row.innerHTML = `
      <strong>Pair #${p.pair_id}</strong>
      <span>${escapeHtml(a.display_name || 'A')} vs ${escapeHtml(b.display_name || 'B')}</span>
      <input type="number" min="0.1" step="0.1" placeholder="HBAR" />
      <button>Bet ★</button>
    `;
    const input = row.querySelector("input");
    const btn = row.querySelector("button");
    btn.onclick = () => {
      if (!input.value) { alert("enter HBAR amount"); return; }
      alert(`Send ${input.value} HBAR to escrow with memo:\nLL:BET:${p.pair_id}\n\nWatch the bar for the bet_placed confirmation.`);
    };
    list.appendChild(row);
  });
  parent.appendChild(list);
}

function escapeHtml(s) {
  return String(s || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

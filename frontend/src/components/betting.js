export async function renderBetting(parent) {
  parent.innerHTML = `<h3>★ Spectator Bets ★</h3>`;
  let status;
  try {
    status = await fetch("/show/active").then((r) => r.json());
  } catch {
    parent.insertAdjacentHTML("beforeend", `<p>(can't reach backend)</p>`);
    return;
  }
  if (!status.active) {
    parent.insertAdjacentHTML("beforeend", `<p>No active show. Come back when one starts.</p>`);
    return;
  }
  const list = document.createElement("div");
  status.pairs.forEach((p) => {
    const row = document.createElement("div");
    row.className = "bet-row";
    row.innerHTML = `
      <strong>Pair #${p.pair_id}</strong>
      <span>P${p.a} vs P${p.b}</span>
      <input type="number" min="0.1" step="0.1" placeholder="HBAR" />
      <button>Bet ★</button>
    `;
    const input = row.querySelector("input");
    const btn = row.querySelector("button");
    btn.onclick = () => {
      if (!input.value) { alert("enter HBAR amount"); return; }
      alert(`Send ${input.value} HBAR to escrow with memo:\nLL:BET:${p.pair_id}\n\nYou'll see "bet_placed" in the bar within a few seconds.`);
    };
    list.appendChild(row);
  });
  parent.appendChild(list);
}

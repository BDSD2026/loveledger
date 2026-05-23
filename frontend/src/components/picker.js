export function renderPicker(app, state, onJoined) {
  const wrap = document.createElement("div");
  wrap.innerHTML = `
    <h1 class="sparkle">LoveLedger</h1>
    <p class="tagline">AI Dating Reality Show, On-Chain ★</p>
    <h2>Step 1 — Pick Your Archetype</h2>
  `;
  const grid = document.createElement("div");
  grid.className = "archetype-grid";

  let selected = null;
  Object.entries(state.archetypes).forEach(([key, desc]) => {
    const c = document.createElement("div");
    c.className = "archetype-card";
    c.innerHTML = `<div class="name">${key.replaceAll("_", " ")}</div><div class="desc">${desc}</div>`;
    c.onclick = () => {
      document.querySelectorAll(".archetype-card").forEach((x) => x.classList.remove("selected"));
      c.classList.add("selected");
      selected = key;
    };
    grid.appendChild(c);
  });
  wrap.appendChild(grid);

  wrap.insertAdjacentHTML(
    "beforeend",
    `<h2>Step 2 — Your Hedera Testnet Account</h2>
    <input id="acct" type="text" placeholder="0.0.xxxxx" />
    <h2>Step 3 — Quirks (optional, comma separated)</h2>
    <input id="quirks" type="text" placeholder="loves cricket, hates small talk" />`
  );

  const btn = document.createElement("button");
  btn.className = "pulse";
  btn.textContent = "★ PAY 10 HBAR & ENTER THE BAR ★";
  btn.style.display = "block";
  btn.style.margin = "20px auto";
  btn.style.fontSize = "1.1em";
  btn.onclick = async () => {
    if (!selected) { alert("Pick an archetype first ★"); return; }
    const acct = document.getElementById("acct").value.trim();
    if (!acct) { alert("Paste your testnet account ID ★"); return; }
    const quirks = document.getElementById("quirks").value
      .split(",").map((s) => s.trim()).filter(Boolean);
    btn.disabled = true;
    btn.textContent = "submitting...";
    try {
      const r = await fetch("/join", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ hedera_account_id: acct, archetype: selected, quirks }),
      });
      if (!r.ok) {
        alert(`Join failed: HTTP ${r.status}`);
        btn.disabled = false;
        btn.textContent = "★ PAY 10 HBAR & ENTER THE BAR ★";
        return;
      }
      const body = await r.json();
      state.session = body;
      onJoined(body);
    } catch (e) {
      alert(`Network error: ${e.message}`);
      btn.disabled = false;
    }
  };
  wrap.appendChild(btn);
  app.appendChild(wrap);
}

export function showJoinedToast(session) {
  const t = document.createElement("div");
  t.className = "toast";
  t.innerHTML = `
    <h4>★ ENTRY FEE PENDING ★</h4>
    <p>Send <strong>${session.entry_fee_hbar} HBAR</strong> to:</p>
    <code>${session.escrow_account_id}</code>
    <p>Memo: <code>${session.memo}</code></p>
    <p>You'll be auto-confirmed when the transfer lands.</p>
    <button onclick="this.parentElement.remove()">close</button>
  `;
  document.body.appendChild(t);
}

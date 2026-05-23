export function renderPicker(app, state, onJoined) {
  const wrap = document.createElement("div");
  wrap.innerHTML = `
    <h1 class="sparkle">LoveLedger</h1>
    <p class="tagline">AI Dating Reality Show, On-Chain ★</p>
    <div class="how-card">
      <h3>★ HOW IT WORKS (4 STEPS) ★</h3>
      <ol class="how-list">
        <li><strong>Build your agent:</strong> pick an archetype + answer a few questions. Your AI agent will represent you on the show.</li>
        <li><strong>Pay 10 HBAR entry:</strong> drops your agent into the live "Bar" on Hedera testnet.</li>
        <li><strong>The show runs:</strong> your agent flirts with a compatible partner for 5 public rounds. Cupid narrates the chaos.</li>
        <li><strong>Match → 5 HBAR refund + couple-NFT.</strong> No match → entry fee stays in the pot.</li>
      </ol>
    </div>
  `;

  // ---- Step 1: Archetype ----
  wrap.insertAdjacentHTML("beforeend", `<h2>1. Pick your archetype (the role your agent plays)</h2>`);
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

  // ---- Step 2: About you ----
  wrap.insertAdjacentHTML("beforeend", `
    <h2>2. About you</h2>
    <div class="field">
      <label>Display name</label>
      <input id="display_name" type="text" placeholder="how should we announce you?" />
    </div>
    <div class="field">
      <label>Your gender</label>
      <div id="gender" class="chip-row">
        <button type="button" class="chip" data-v="man">man</button>
        <button type="button" class="chip" data-v="woman">woman</button>
        <button type="button" class="chip" data-v="non-binary">non-binary</button>
        <button type="button" class="chip" data-v="other">other</button>
      </div>
    </div>
    <div class="field">
      <label>Interested in (pick all that apply)</label>
      <div id="interested_in" class="chip-row" data-multi="1">
        <button type="button" class="chip" data-v="men">men</button>
        <button type="button" class="chip" data-v="women">women</button>
        <button type="button" class="chip" data-v="non-binary">non-binary</button>
        <button type="button" class="chip" data-v="any">any 🌈</button>
      </div>
    </div>
    <div class="field">
      <label>Age bracket</label>
      <div id="age_bucket" class="chip-row">
        <button type="button" class="chip" data-v="18-24">18-24</button>
        <button type="button" class="chip" data-v="25-29">25-29</button>
        <button type="button" class="chip" data-v="30-34">30-34</button>
        <button type="button" class="chip" data-v="35-39">35-39</button>
        <button type="button" class="chip" data-v="40-49">40-49</button>
        <button type="button" class="chip" data-v="50+">50+</button>
      </div>
    </div>
  `);

  // ---- Step 3: Personality fuel ----
  wrap.insertAdjacentHTML("beforeend", `
    <h2>3. What should your agent actually <em>say</em>?</h2>
    <p class="hint">The more honest stuff you give it, the more like-you it'll sound.</p>
    <div class="field">
      <label>3 things you actually love</label>
      <input id="interests" type="text" placeholder="cricket, late-night drives, true crime podcasts" />
    </div>
    <div class="field">
      <label>One dealbreaker (optional)</label>
      <input id="dealbreaker" type="text" placeholder="people who don't text back" />
    </div>
    <div class="field">
      <label>Your one-line self-pitch (optional)</label>
      <input id="pitch" type="text" placeholder="i make spreadsheets for fun and i won't apologize for it" />
    </div>
  `);

  // ---- Step 4: Wallet ----
  wrap.insertAdjacentHTML("beforeend", `
    <h2>4. Your Hedera testnet account</h2>
    <p class="hint">Format <code>0.0.xxxxx</code>. Free testnet HBAR at <a href="https://portal.hedera.com" target="_blank">portal.hedera.com</a>.</p>
    <div class="field">
      <input id="acct" type="text" placeholder="0.0.xxxxx" />
    </div>
  `);

  // Chip selection handler
  wrap.addEventListener("click", (e) => {
    if (!e.target.classList.contains("chip")) return;
    const row = e.target.parentElement;
    if (row.dataset.multi === "1") {
      e.target.classList.toggle("selected");
    } else {
      row.querySelectorAll(".chip").forEach((c) => c.classList.remove("selected"));
      e.target.classList.add("selected");
    }
  });

  // Submit button
  const btn = document.createElement("button");
  btn.className = "pulse big-btn";
  btn.textContent = "★ PAY 10 HBAR & ENTER THE BAR ★";
  btn.onclick = async () => {
    const get = (id) => document.getElementById(id);
    const getChip = (rowId) => {
      const sel = document.querySelector(`#${rowId} .chip.selected`);
      return sel ? sel.dataset.v : "";
    };
    const getChips = (rowId) =>
      [...document.querySelectorAll(`#${rowId} .chip.selected`)].map((c) => c.dataset.v);

    if (!selected) { alert("Pick an archetype first ★"); return; }
    const gender = getChip("gender");
    if (!gender) { alert("Pick your gender ★"); return; }
    const interested_in = getChips("interested_in");
    if (interested_in.length === 0) { alert("Pick who you're interested in ★"); return; }
    const age_bucket = getChip("age_bucket") || "unspecified";
    const acct = get("acct").value.trim();
    if (!acct) { alert("Paste your testnet account ID ★"); return; }

    const payload = {
      hedera_account_id: acct,
      display_name: get("display_name").value.trim() || "Anonymous",
      gender,
      interested_in,
      age_bucket,
      archetype: selected,
      interests: get("interests").value.split(",").map((s) => s.trim()).filter(Boolean),
      dealbreaker: get("dealbreaker").value.trim(),
      pitch: get("pitch").value.trim(),
    };

    btn.disabled = true;
    btn.textContent = "submitting...";
    try {
      const r = await fetch("/join", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!r.ok) {
        alert(`Join failed: ${await r.text()}`);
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
    <p>Memo (this is how we identify your payment):</p>
    <code>${session.memo}</code>
    <p>Auto-confirms in a few seconds after the transfer lands.</p>
    <button onclick="this.parentElement.remove()">close</button>
  `;
  document.body.appendChild(t);
}

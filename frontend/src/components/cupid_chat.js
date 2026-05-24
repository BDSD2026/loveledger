export function renderCupidChat(parent, state) {
  const container = document.createElement("div");
  container.className = "cupid-console-card";
  container.innerHTML = `
    <h3>★ CUPID'S AI HYPE CONSOLE ★</h3>
    <p class="hint">Chat with the Cupid AI Agent! Ask Cupid to perform on-chain actions like checking balances, tipping HBAR to players, or posting consensus shoutouts.</p>
    
    <div id="cupid-chat-history" class="cupid-chat-history">
      <div class="cupid-msg system">🎤 CUPID: Yo! Type something to start, chat! Ask me to 'check balance of 0.0.xxxxx', 'tip 2 HBAR to 0.0.xxxxx', or 'shoutout Hello chat!' to execute real Hedera transactions! 🔥🚀</div>
    </div>
    
    <div class="cupid-input-row">
      <input type="text" id="cupid-input-field" placeholder="Ask Cupid: e.g. check balance of 0.0.12345 or tip 1 HBAR to 0.0.54321..." />
      <button id="cupid-send-btn">Send ★</button>
    </div>
  `;

  parent.appendChild(container);

  const input = container.querySelector("#cupid-input-field");
  const btn = container.querySelector("#cupid-send-btn");
  const history = container.querySelector("#cupid-chat-history");

  async function handleSend() {
    const text = input.value.trim();
    if (!text) return;

    input.value = "";
    appendMessage("user", text);

    const loadingMsg = appendMessage("system", "🎤 CUPID: Hold on chat, I'm cooking... 🍲🔥");

    // Fetch user account ID or default
    const userAcc = state.session ? state.session.escrow_account_id : "0.0.0";

    try {
      btn.disabled = true;
      const res = await fetch("/api/cupid/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, account_id: userAcc }),
      });
      btn.disabled = false;

      if (loadingMsg) loadingMsg.remove();

      if (!res.ok) {
        appendMessage("system", `🚨 ERROR: Couldn't reach Cupid! status=${res.status}`);
        return;
      }

      const body = await res.json();
      appendMessage("cupid", body.response);

      if (body.tx_id) {
        // Hedera tx IDs are 0.0.x@s.n; HashScan wants 0.0.x-s-n
        const slug = String(body.tx_id).replace("@", "-").replace(/\.(?=\d+$)/, "-");
        appendMessage("system", `🔗 ON-CHAIN: <a href="https://hashscan.io/testnet/transaction/${slug}" target="_blank">view tx on HashScan ↗</a>`);
      }
      if (body.hcs_sequence) {
        appendMessage("system", `📜 HCS sequence #${body.hcs_sequence} appended to the on-chain topic.`);
      }
    } catch (e) {
      btn.disabled = false;
      if (loadingMsg) loadingMsg.remove();
      appendMessage("system", `🚨 ERROR: Network failed: ${e.message}`);
    }
  }

  btn.onclick = handleSend;
  input.onkeydown = (e) => {
    if (e.key === "Enter") handleSend();
  };

  function appendMessage(sender, htmlText) {
    const msg = document.createElement("div");
    msg.className = `cupid-msg ${sender}`;
    if (sender === "user") {
      msg.innerHTML = `<strong>You:</strong> ${escapeHtml(htmlText)}`;
    } else if (sender === "cupid") {
      msg.innerHTML = `<strong>🎤 CUPID:</strong> ${escapeHtml(htmlText)}`;
    } else {
      // system can contain html links
      msg.innerHTML = htmlText;
    }
    history.appendChild(msg);
    history.scrollTop = history.scrollHeight;
    return msg;
  }
}

function escapeHtml(s) {
  return String(s || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

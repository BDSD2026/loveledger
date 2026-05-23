export function connectWS(onEvent) {
  let ws;
  const open = () => {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${proto}//${location.host}/ws`);
    ws.onopen = () => console.log("[ws] connected");
    ws.onmessage = (m) => {
      try {
        const ev = JSON.parse(m.data);
        onEvent(ev);
      } catch (e) {
        console.warn("[ws] bad payload", e);
      }
    };
    ws.onclose = () => {
      console.warn("[ws] closed, reconnecting in 2s");
      setTimeout(open, 2000);
    };
    ws.onerror = (e) => console.error("[ws] error", e);
  };
  open();
}

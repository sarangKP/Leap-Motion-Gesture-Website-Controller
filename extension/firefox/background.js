const WS_URL = "ws://localhost:8765/ws";
const MAX_BACKOFF_MS = 30000;

let ws = null;
let backoffMs = 1000;

function connect() {
  ws = new WebSocket(WS_URL);

  ws.addEventListener("open", () => {
    console.log("[leap] connected to gesture controller");
    backoffMs = 1000;
  });

  ws.addEventListener("message", (event) => {
    let data;
    try {
      data = JSON.parse(event.data);
    } catch {
      return;
    }
    if (data.event !== "gesture_fired" || !data.gesture) return;

    browser.tabs.query({ active: true, currentWindow: true }).then((tabs) => {
      if (!tabs.length) return;
      browser.tabs.sendMessage(tabs[0].id, { gesture: data.gesture }).catch(() => {
        // Tab may not have the content script — ignore silently
      });
    });
  });

  ws.addEventListener("close", () => {
    console.log(`[leap] disconnected, retrying in ${backoffMs}ms`);
    setTimeout(connect, backoffMs);
    backoffMs = Math.min(backoffMs * 2, MAX_BACKOFF_MS);
  });

  ws.addEventListener("error", () => {
    // close event fires after error, reconnect handled there
  });
}

connect();

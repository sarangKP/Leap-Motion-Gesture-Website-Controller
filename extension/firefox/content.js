const isGoogleSlides = location.hostname === "docs.google.com";
const isPresenting   = location.pathname.includes("/present");

const GESTURE_KEYS = {
  next_slide: { key: "ArrowRight", code: "ArrowRight", keyCode: 39 },
  prev_slide:  { key: "ArrowLeft",  code: "ArrowLeft",  keyCode: 37 },
};

function sendKey({ key, code, keyCode }) {
  const target = document.activeElement || document.body;
  const opts = { key, code, keyCode, which: keyCode, bubbles: true, cancelable: true };
  target.dispatchEvent(new KeyboardEvent("keydown", opts));
  target.dispatchEvent(new KeyboardEvent("keyup",   opts));
}

function toggleFullscreen() {
  if (isGoogleSlides) {
    // Present view: Escape exits the slideshow
    // Editor view: F5 opens the slideshow
    sendKey(isPresenting
      ? { key: "Escape", code: "Escape", keyCode: 27 }
      : { key: "F5",     code: "F5",     keyCode: 116 });
    return;
  }
  // Canva on Firefox: 'f' key — fullscreen blocked by isTrusted, best effort
  sendKey({ key: "f", code: "KeyF", keyCode: 70 });
}

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.gesture === "fullscreen_toggle") {
    toggleFullscreen();
    return;
  }
  const keyDef = GESTURE_KEYS[msg.gesture];
  if (!keyDef) return;
  sendKey(keyDef);
});

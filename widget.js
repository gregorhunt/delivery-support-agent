/**
 * SwiftShip Customer Support Widget
 *
 * Embeddable chat bubble for Shopify (or any website).
 *
 * Usage — add this tag before </body> in your Shopify theme.liquid:
 *   <script src="https://YOUR-SERVER/widget.js" data-server="https://YOUR-SERVER"></script>
 */
(function () {
  "use strict";

  // ── Config ────────────────────────────────────────────────────────────────

  const script =
    document.currentScript ||
    document.querySelector('script[data-server]');
  const SERVER_URL = (script && script.getAttribute("data-server")) || "";
  const SESSION_KEY = "swiftship_session_id";

  // ── Styles ────────────────────────────────────────────────────────────────

  const css = `
    #ss-widget * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }

    #ss-bubble {
      position: fixed; bottom: 24px; right: 24px; z-index: 9999;
      width: 56px; height: 56px; border-radius: 50%;
      background: #1a365d; border: none; cursor: pointer;
      box-shadow: 0 4px 16px rgba(0,0,0,.25);
      display: flex; align-items: center; justify-content: center;
      transition: transform .15s, box-shadow .15s;
    }
    #ss-bubble:hover { transform: scale(1.08); box-shadow: 0 6px 20px rgba(0,0,0,.3); }
    #ss-bubble svg { width: 26px; height: 26px; fill: #fff; }

    #ss-window {
      position: fixed; bottom: 92px; right: 24px; z-index: 9998;
      width: 360px; max-height: 540px;
      background: #fff; border-radius: 16px;
      box-shadow: 0 8px 32px rgba(0,0,0,.18);
      display: flex; flex-direction: column; overflow: hidden;
      transition: opacity .2s, transform .2s;
    }
    #ss-window.ss-hidden { opacity: 0; transform: translateY(12px) scale(.97); pointer-events: none; }

    #ss-header {
      background: #1a365d; color: #fff; padding: 14px 16px;
      display: flex; align-items: center; gap: 10px;
    }
    #ss-header-avatar {
      width: 36px; height: 36px; border-radius: 50%;
      background: #2b4a7e; display: flex; align-items: center; justify-content: center;
    }
    #ss-header-avatar svg { width: 20px; height: 20px; fill: #fff; }
    #ss-header-info { flex: 1; }
    #ss-header-name { font-size: 14px; font-weight: 600; line-height: 1.2; }
    #ss-header-status { font-size: 11px; color: #a8c4e0; display: flex; align-items: center; gap: 4px; }
    #ss-header-status::before {
      content: ''; display: inline-block; width: 7px; height: 7px;
      border-radius: 50%; background: #48bb78;
    }
    #ss-close {
      background: none; border: none; cursor: pointer; padding: 4px;
      color: #a8c4e0; display: flex; align-items: center;
    }
    #ss-close:hover { color: #fff; }
    #ss-close svg { width: 18px; height: 18px; stroke: currentColor; fill: none; }

    #ss-messages {
      flex: 1; overflow-y: auto; padding: 16px; display: flex;
      flex-direction: column; gap: 10px; min-height: 0;
      scroll-behavior: smooth;
    }
    #ss-messages::-webkit-scrollbar { width: 4px; }
    #ss-messages::-webkit-scrollbar-thumb { background: #e2e8f0; border-radius: 4px; }

    .ss-msg {
      max-width: 82%; padding: 10px 13px; border-radius: 14px;
      font-size: 13.5px; line-height: 1.5; word-wrap: break-word;
    }
    .ss-msg-agent {
      background: #f0f4fa; color: #1a202c;
      align-self: flex-start; border-bottom-left-radius: 4px;
    }
    .ss-msg-user {
      background: #1a365d; color: #fff;
      align-self: flex-end; border-bottom-right-radius: 4px;
    }

    .ss-typing {
      display: flex; gap: 4px; align-items: center;
      padding: 10px 13px; background: #f0f4fa;
      border-radius: 14px; border-bottom-left-radius: 4px;
      align-self: flex-start;
    }
    .ss-typing span {
      width: 7px; height: 7px; border-radius: 50%; background: #718096;
      animation: ss-bounce .9s infinite;
    }
    .ss-typing span:nth-child(2) { animation-delay: .15s; }
    .ss-typing span:nth-child(3) { animation-delay: .3s; }
    @keyframes ss-bounce {
      0%, 80%, 100% { transform: translateY(0); }
      40% { transform: translateY(-6px); }
    }

    #ss-input-row {
      display: flex; gap: 8px; padding: 12px;
      border-top: 1px solid #e2e8f0;
    }
    #ss-input {
      flex: 1; border: 1.5px solid #e2e8f0; border-radius: 20px;
      padding: 8px 14px; font-size: 13.5px; outline: none;
      resize: none; line-height: 1.4; max-height: 100px; overflow-y: auto;
      transition: border-color .15s;
    }
    #ss-input:focus { border-color: #1a365d; }
    #ss-send {
      width: 38px; height: 38px; flex-shrink: 0; border-radius: 50%;
      background: #1a365d; border: none; cursor: pointer;
      display: flex; align-items: center; justify-content: center;
      transition: background .15s; align-self: flex-end;
    }
    #ss-send:hover { background: #2b4a7e; }
    #ss-send:disabled { background: #a0aec0; cursor: default; }
    #ss-send svg { width: 16px; height: 16px; fill: #fff; }

    #ss-powered {
      text-align: center; font-size: 10px; color: #a0aec0;
      padding: 4px 0 8px; letter-spacing: .3px;
    }

    @media (max-width: 420px) {
      #ss-window { width: calc(100vw - 16px); right: 8px; bottom: 80px; }
      #ss-bubble { bottom: 16px; right: 12px; }
    }
  `;

  // ── DOM ───────────────────────────────────────────────────────────────────

  function injectStyles() {
    const el = document.createElement("style");
    el.textContent = css;
    document.head.appendChild(el);
  }

  function buildWidget() {
    const wrapper = document.createElement("div");
    wrapper.id = "ss-widget";
    wrapper.innerHTML = `
      <div id="ss-window" class="ss-hidden">
        <div id="ss-header">
          <div id="ss-header-avatar">
            <svg viewBox="0 0 24 24"><path d="M20 8h-3V4H3c-1.1 0-2 .9-2 2v11h2c0 1.66 1.34 3 3 3s3-1.34 3-3h6c0 1.66 1.34 3 3 3s3-1.34 3-3h2v-5l-3-4zM6 18.5c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5zm13.5-9l1.96 2.5H17V9.5h2.5zm-1.5 9c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5z"/></svg>
          </div>
          <div id="ss-header-info">
            <div id="ss-header-name">SwiftShip Support</div>
            <div id="ss-header-status">Online</div>
          </div>
          <button id="ss-close" aria-label="Close chat">
            <svg viewBox="0 0 24 24" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>

        <div id="ss-messages"></div>

        <div id="ss-input-row">
          <textarea id="ss-input" rows="1" placeholder="Type a message…" aria-label="Chat message"></textarea>
          <button id="ss-send" aria-label="Send" disabled>
            <svg viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>
          </button>
        </div>
        <div id="ss-powered">Powered by Claude AI</div>
      </div>

      <button id="ss-bubble" aria-label="Open support chat">
        <svg viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z"/></svg>
      </button>
    `;
    document.body.appendChild(wrapper);
  }

  // ── State & logic ─────────────────────────────────────────────────────────

  let isOpen = false;
  let isBusy = false;
  let sessionId = sessionStorage.getItem(SESSION_KEY) || null;
  let currentAgentEl = null; // The message bubble being streamed into

  function toggleChat() {
    isOpen = !isOpen;
    document.getElementById("ss-window").classList.toggle("ss-hidden", !isOpen);
    if (isOpen && document.getElementById("ss-messages").children.length === 0) {
      showGreeting();
    }
    if (isOpen) {
      setTimeout(() => document.getElementById("ss-input").focus(), 200);
    }
  }

  function showGreeting() {
    addAgentMessage(
      "Hi there! 👋 I'm the SwiftShip support assistant. I can help you track a package, schedule redelivery, file a claim, or process a refund. How can I help you today?"
    );
  }

  function addAgentMessage(text) {
    const el = document.createElement("div");
    el.className = "ss-msg ss-msg-agent";
    el.textContent = text;
    appendMessage(el);
    return el;
  }

  function addUserMessage(text) {
    const el = document.createElement("div");
    el.className = "ss-msg ss-msg-user";
    el.textContent = text;
    appendMessage(el);
  }

  function showTyping() {
    const el = document.createElement("div");
    el.className = "ss-typing";
    el.id = "ss-typing";
    el.innerHTML = "<span></span><span></span><span></span>";
    appendMessage(el);
    return el;
  }

  function removeTyping() {
    const el = document.getElementById("ss-typing");
    if (el) el.remove();
  }

  function appendMessage(el) {
    const container = document.getElementById("ss-messages");
    container.appendChild(el);
    container.scrollTop = container.scrollHeight;
  }

  function scrollToBottom() {
    const container = document.getElementById("ss-messages");
    container.scrollTop = container.scrollHeight;
  }

  function setBusy(busy) {
    isBusy = busy;
    document.getElementById("ss-send").disabled = busy || !document.getElementById("ss-input").value.trim();
    document.getElementById("ss-input").disabled = busy;
  }

  async function sendMessage() {
    const input = document.getElementById("ss-input");
    const text = input.value.trim();
    if (!text || isBusy) return;

    input.value = "";
    input.style.height = "";
    setBusy(true);
    addUserMessage(text);
    const typingEl = showTyping();

    try {
      const res = await fetch(`${SERVER_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, session_id: sessionId }),
      });

      if (!res.ok) throw new Error(`Server error ${res.status}`);

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let agentEl = null;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop(); // keep any incomplete line

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          let event;
          try { event = JSON.parse(line.slice(6)); } catch { continue; }

          if (event.type === "session") {
            sessionId = event.session_id;
            sessionStorage.setItem(SESSION_KEY, sessionId);

          } else if (event.type === "text") {
            if (!agentEl) {
              typingEl.remove();
              agentEl = document.createElement("div");
              agentEl.className = "ss-msg ss-msg-agent";
              appendMessage(agentEl);
            }
            agentEl.textContent += event.delta;
            scrollToBottom();

          } else if (event.type === "done") {
            // Stream complete
          }
        }
      }

      if (!agentEl) {
        // Nothing was streamed (shouldn't happen)
        typingEl.remove();
      }
    } catch (err) {
      typingEl.remove();
      addAgentMessage("Sorry, I couldn't connect to the support service. Please try again in a moment.");
      console.error("[SwiftShip widget]", err);
    } finally {
      setBusy(false);
    }
  }

  // ── Event listeners ───────────────────────────────────────────────────────

  function attachListeners() {
    document.getElementById("ss-bubble").addEventListener("click", toggleChat);
    document.getElementById("ss-close").addEventListener("click", toggleChat);
    document.getElementById("ss-send").addEventListener("click", sendMessage);

    const input = document.getElementById("ss-input");

    input.addEventListener("input", function () {
      // Auto-resize textarea
      this.style.height = "auto";
      this.style.height = Math.min(this.scrollHeight, 100) + "px";
      document.getElementById("ss-send").disabled = isBusy || !this.value.trim();
    });

    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
      }
    });
  }

  // ── Init ──────────────────────────────────────────────────────────────────

  function init() {
    injectStyles();
    buildWidget();
    attachListeners();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

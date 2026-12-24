(() => {
  "use strict";
  const $ = (selector) => document.querySelector(selector);
  const state = { sessionId: null, sessions: [], busy: false, toastTimer: null };
  const tokenKey = "gaia-api-token";

  function headers(extra = {}) {
    const token = sessionStorage.getItem(tokenKey);
    return { "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token } : {}), ...extra };
  }
  async function api(path, options = {}) {
    const response = await fetch(path, { ...options, headers: headers(options.headers || {}) });
    let data;
    try { data = await response.json(); } catch { data = {}; }
    if (!response.ok) {
      if (response.status === 401) openSettings();
      throw new Error(data.error || ("Request failed (" + response.status + ")"));
    }
    return data;
  }
  function toast(message) {
    const element = $("#toast");
    element.textContent = message;
    element.classList.add("visible");
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => element.classList.remove("visible"), 2600);
  }
  function openSettings() {
    $("#api-token").value = sessionStorage.getItem(tokenKey) || "";
    $("#settings-modal").hidden = false;
    $("#api-token").focus();
  }
  function setBusy(busy) {
    state.busy = busy;
    $("#send-button").disabled = busy;
    $("#send-button").querySelector("span:first-child").textContent = busy ? "Working" : "Send";
  }
  function showConversation() {
    $("#welcome-panel").hidden = true;
    $("#conversation-panel").hidden = false;
  }
  function addMessage(role, content, timestamp = new Date().toISOString()) {
    const row = document.createElement("article");
    row.className = "message " + role;
    const avatar = document.createElement("span");
    avatar.className = "message-avatar";
    avatar.textContent = role === "user" ? "Y" : "G";
    const body = document.createElement("div");
    body.className = "message-body";
    const label = document.createElement("span");
    label.className = "message-label";
    label.textContent = role === "user" ? "YOU" : "GAIA";
    const text = document.createElement("div");
    text.className = "message-content";
    text.textContent = content;
    const time = document.createElement("time");
    time.className = "message-time";
    const date = new Date(timestamp);
    time.textContent = Number.isNaN(date.getTime()) ? "" : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    body.append(label, text, time);
    row.append(avatar, body);
    $("#message-stream").append(row);
    $("#message-stream").lastElementChild?.scrollIntoView({ behavior: "smooth", block: "end" });
  }
  function showThinking() {
    const row = document.createElement("div");
    row.className = "message thinking-row";
    row.id = "thinking-indicator";
    const avatar = document.createElement("span");
    avatar.className = "message-avatar";
    avatar.textContent = "G";
    const dots = document.createElement("div");
    dots.className = "message-body thinking";
    for (let i = 0; i < 3; i += 1) dots.append(document.createElement("span"));
    row.append(avatar, dots);
    $("#message-stream").append(row);
    row.scrollIntoView({ behavior: "smooth", block: "end" });
  }
  function renderPlan(items) {
    const panel = $("#plan-panel");
    const list = $("#plan-list");
    list.replaceChildren();
    if (!Array.isArray(items) || items.length === 0) { panel.hidden = true; return; }
    items.forEach((item) => { const li = document.createElement("li"); li.textContent = item; list.append(li); });
    panel.hidden = false;
  }
  function renderSessions() {
    const list = $("#session-list");
    list.replaceChildren();
    if (state.sessions.length === 0) {
      const empty = document.createElement("p");
      empty.className = "muted empty-sessions";
      empty.textContent = "Your conversations will appear here.";
      list.append(empty);
      return;
    }
    state.sessions.forEach((session) => {
      const button = document.createElement("button");
      button.className = "session-link" + (session.id === state.sessionId ? " selected" : "");
      button.type = "button";
      button.textContent = session.title || "New conversation";
      const detail = document.createElement("small");
      detail.textContent = session.message_count + " messages";
      button.append(detail);
      button.addEventListener("click", () => loadSession(session.id));
      list.append(button);
    });
  }
  async function refreshOverview() {
    const pair = await Promise.all([api("/api/overview"), api("/api/sessions")]);
    const overview = pair[0], sessions = pair[1];
    $("#metric-sessions").textContent = overview.sessions;
    $("#metric-messages").textContent = overview.messages;
    state.sessions = sessions.sessions || [];
    renderSessions();
    const remote = overview.mode === "remote";
    $("#mode-pill").classList.toggle("remote", remote);
    $("#mode-pill").replaceChildren();
    const dot = document.createElement("span");
    dot.className = "mode-dot";
    $("#mode-pill").append(dot, document.createTextNode(remote ? "MODEL CONNECTED" : "LOCAL MODE"));
    $("#runtime-mode").textContent = remote ? "Model-assisted" : "Local reasoning";
    $("#runtime-status").textContent = remote ? "Provider configured" : "Deterministic fallback";
    $("#connection-label").textContent = "Runtime online";
    $("#connection-detail").textContent = remote ? "Model adapter ready" : "Local tools available";
    $("#connection-orb").classList.remove("offline");
  }
  async function loadSession(sessionId) {
    try {
      const result = await api("/api/sessions/" + encodeURIComponent(sessionId));
      state.sessionId = sessionId;
      $("#welcome-panel").hidden = true;
      $("#conversation-panel").hidden = false;
      $("#message-stream").replaceChildren();
      result.messages.forEach((message) => addMessage(message.role, message.content, message.created_at));
      $("#current-title").textContent = result.session.title;
      $("#plan-panel").hidden = true;
      renderSessions();
    } catch (error) { toast(error.message); }
  }
  async function newSession() {
    try {
      const result = await api("/api/sessions", { method: "POST", body: "{}" });
      state.sessionId = result.session.id;
      $("#welcome-panel").hidden = true;
      $("#conversation-panel").hidden = false;
      $("#message-stream").replaceChildren();
      $("#plan-panel").hidden = true;
      $("#current-title").textContent = "New conversation";
      await refreshOverview();
      $("#message-input").focus();
    } catch (error) { toast(error.message); }
  }
  async function sendMessage(text) {
    const content = text.trim();
    if (!content || state.busy) return;
    setBusy(true);
    try {
      if (!state.sessionId) {
        const created = await api("/api/sessions", { method: "POST", body: "{}" });
        state.sessionId = created.session.id;
      }
      showConversation();
      addMessage("user", content);
      $("#message-input").value = "";
      showThinking();
      const result = await api("/api/sessions/" + encodeURIComponent(state.sessionId) + "/messages", {
        method: "POST", body: JSON.stringify({ message: content })
      });
      $("#thinking-indicator")?.remove();
      addMessage("assistant", result.response);
      renderPlan(result.plan);
      $("#current-title").textContent = result.session.title || "Conversation";
      await refreshOverview();
    } catch (error) {
      $("#thinking-indicator")?.remove();
      toast(error.message);
      if ($("#message-stream").lastElementChild?.classList.contains("user")) {
        addMessage("assistant", "I could not complete that request: " + error.message);
      }
    } finally { setBusy(false); $("#message-input").focus(); }
  }
  async function calculate(expression) {
    const result = await api("/api/tools/calculator", { method: "POST", body: JSON.stringify({ expression }) });
    $("#calculator-result").textContent = "Result: " + result.result;
  }
  async function getTime() {
    const result = await api("/api/tools/get_current_time", { method: "POST", body: "{}" });
    $("#time-result").textContent = result.utc;
  }
  async function initialize() {
    try {
      await api("/api/health");
      await refreshOverview();
    } catch (error) {
      $("#connection-label").textContent = "Connection issue";
      $("#connection-detail").textContent = "Check server or access token";
      $("#connection-orb").classList.add("offline");
      if (error.message.includes("Authentication")) openSettings();
      else toast(error.message);
    }
  }

  $("#composer").addEventListener("submit", (event) => { event.preventDefault(); sendMessage($("#message-input").value); });
  $("#message-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); $("#composer").requestSubmit(); }
  });
  $("#new-session").addEventListener("click", newSession);
  $("#refresh-sessions").addEventListener("click", () => refreshOverview().catch((error) => toast(error.message)));
  $("#open-settings").addEventListener("click", openSettings);
  $("#open-help").addEventListener("click", () => sendMessage("Help me understand GAIA's capabilities and current runtime mode."));
  $("[data-close-modal]").addEventListener("click", () => { $("#settings-modal").hidden = true; });
  $("#save-token").addEventListener("click", async () => {
    const value = $("#api-token").value.trim();
    if (value) sessionStorage.setItem(tokenKey, value); else sessionStorage.removeItem(tokenKey);
    $("#settings-modal").hidden = true;
    await initialize();
  });
  $("#clear-token").addEventListener("click", () => {
    sessionStorage.removeItem(tokenKey);
    $("#api-token").value = "";
    toast("Browser token cleared.");
  });
  $("#calculator-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = $("#calculator-input");
    try { await calculate(input.value); } catch (error) { $("#calculator-result").textContent = error.message; }
  });
  $("#get-time").addEventListener("click", () => getTime().catch((error) => { $("#time-result").textContent = error.message; }));
  document.querySelectorAll("[data-prompt]").forEach((button) => button.addEventListener("click", () => sendMessage(button.dataset.prompt)));
  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); newSession(); }
    if (event.key === "Escape") $("#settings-modal").hidden = true;
  });
  initialize();
})();

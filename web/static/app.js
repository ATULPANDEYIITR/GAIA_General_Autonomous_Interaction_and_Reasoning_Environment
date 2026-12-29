(() => {
  "use strict";
  const $ = (selector) => document.querySelector(selector);
  const state = {
    sessionId: null, sessions: [], workflows: [], workflowId: null,
    sessionFilter: "", accent: "aurora", busy: false, toastTimer: null
  };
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

  const accentPalettes = ["aurora", "ember", "jade"];
  const accentLabels = { aurora: "Aurora", ember: "Ember", jade: "Jade" };

  function applyAccentPalette(palette, notify = false) {
    const selected = accentPalettes.includes(palette) ? palette : "aurora";
    state.accent = selected;
    document.documentElement.dataset.accent = selected;
    try { localStorage.setItem("gaia-accent-palette", selected); } catch { /* Storage can be disabled by browser policy. */ }
    const button = $("#cycle-accent");
    if (button) {
      button.title = "Accent palette: " + accentLabels[selected] + " · click to change";
      button.setAttribute("aria-label", "Accent palette: " + accentLabels[selected] + ". Change palette.");
      button.dataset.palette = selected;
    }
    if (notify) toast(accentLabels[selected] + " palette enabled.");
  }

  function cycleAccentPalette() {
    const index = accentPalettes.indexOf(state.accent);
    applyAccentPalette(accentPalettes[(index + 1) % accentPalettes.length], true);
  }

  function initializeAccentPalette() {
    let saved = "aurora";
    try { saved = localStorage.getItem("gaia-accent-palette") || saved; } catch { /* Use the default palette. */ }
    applyAccentPalette(saved);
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
    if (role === "assistant") {
      const actions = document.createElement("div");
      actions.className = "message-actions";
      const copyButton = document.createElement("button");
      copyButton.type = "button";
      copyButton.className = "message-copy";
      copyButton.textContent = "Copy";
      copyButton.setAttribute("aria-label", "Copy GAIA response");
      copyButton.addEventListener("click", () => copyResponse(content, copyButton));
      actions.append(copyButton);
      body.append(actions);
    }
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

  function renderPlan(items, memoryCount = 0) {
    const panel = $("#plan-panel");
    const list = $("#plan-list");
    list.replaceChildren();
    if (!Array.isArray(items) || items.length === 0) {
      panel.hidden = true;
      return;
    }
    items.forEach((item) => {
      const li = document.createElement("li");
      li.textContent = item;
      list.append(li);
    });
    $("#memory-recall").textContent = memoryCount ? memoryCount + " memories recalled" : "";
    panel.hidden = false;
  }

  function renderSessions() {
    const list = $("#session-list");
    list.replaceChildren();
    const filter = state.sessionFilter.trim().toLocaleLowerCase();
    const visibleSessions = state.sessions.filter((session) =>
      !filter || (session.title || "New conversation").toLocaleLowerCase().includes(filter)
    );
    if (visibleSessions.length === 0) {
      const empty = document.createElement("p");
      empty.className = "muted empty-sessions";
      empty.textContent = state.sessions.length && filter
        ? "No conversations match this filter."
        : "Your conversations will appear here.";
      list.append(empty);
      return;
    }
    visibleSessions.forEach((session) => {
      const item = document.createElement("div");
      item.className = "session-item";
      const openButton = document.createElement("button");
      openButton.className = "session-link" + (session.id === state.sessionId ? " selected" : "");
      openButton.type = "button";
      openButton.textContent = session.title || "New conversation";
      openButton.setAttribute("aria-current", session.id === state.sessionId ? "true" : "false");
      const detail = document.createElement("small");
      detail.textContent = session.message_count + " messages";
      openButton.append(detail);
      openButton.addEventListener("click", () => loadSession(session.id));

      const deleteButton = document.createElement("button");
      deleteButton.className = "session-delete";
      deleteButton.type = "button";
      deleteButton.textContent = "Delete";
      deleteButton.setAttribute("aria-label", "Delete conversation: " + (session.title || "New conversation"));
      deleteButton.addEventListener("click", () => deleteSession(session.id));
      item.append(openButton, deleteButton);
      list.append(item);
    });
  }

  function renderWorkflowList() {
    const list = $("#workflow-list");
    list.replaceChildren();
    if (state.workflows.length === 0) {
      const empty = document.createElement("p");
      empty.className = "workflow-list-empty";
      empty.textContent = "No workflows yet.";
      list.append(empty);
      return;
    }
    state.workflows.slice(0, 6).forEach((workflow) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "workflow-item" + (workflow.id === state.workflowId ? " selected" : "");
      const title = document.createElement("span");
      title.className = "workflow-item-title";
      title.textContent = workflow.title;
      const badge = document.createElement("span");
      badge.className = "workflow-status " + workflow.status;
      badge.textContent = workflow.status.replace("_", " ");
      button.append(title, badge);
      button.addEventListener("click", () => loadWorkflow(workflow.id));
      list.append(button);
    });
  }

  function renderWorkflowDetail(workflow) {
    const detail = $("#workflow-detail");
    detail.replaceChildren();
    if (!workflow) {
      detail.hidden = true;
      return;
    }
    detail.hidden = false;
    const completed = workflow.steps.filter((step) => step.status === "completed").length;
    const total = workflow.steps.length;
    const header = document.createElement("div");
    header.className = "workflow-detail-head";
    const title = document.createElement("strong");
    title.textContent = workflow.title;
    const status = document.createElement("span");
    status.className = "workflow-status " + workflow.status;
    status.textContent = workflow.status.replace("_", " ");
    header.append(title, status);
    const progressLabel = document.createElement("div");
    progressLabel.className = "workflow-progress-label";
    const progressText = document.createElement("span");
    progressText.textContent = "Progress";
    const progressValue = document.createElement("span");
    progressValue.textContent = completed + " / " + total + " complete";
    progressLabel.append(progressText, progressValue);
    const progress = document.createElement("progress");
    progress.className = "workflow-progress";
    progress.max = total || 1;
    progress.value = completed;
    progress.setAttribute("aria-label", "Workflow completion");
    const steps = document.createElement("div");
    steps.className = "workflow-steps";
    const completedIds = new Set(workflow.steps.filter((step) => step.status === "completed").map((step) => step.id));
    workflow.steps.forEach((step) => {
      const card = document.createElement("article");
      card.className = "workflow-step";
      const stepTop = document.createElement("div");
      stepTop.className = "workflow-step-top";
      const stepTitle = document.createElement("strong");
      stepTitle.className = "workflow-step-title";
      stepTitle.textContent = step.position + ". " + step.title;
      const stepStatus = document.createElement("span");
      stepStatus.className = "step-status " + step.status;
      stepStatus.textContent = step.status.replace("_", " ");
      stepTop.append(stepTitle, stepStatus);
      const description = document.createElement("p");
      description.className = "workflow-step-description";
      description.textContent = step.description;
      card.append(stepTop, description);
      if (step.depends_on.length) {
        const deps = document.createElement("div");
        deps.className = "workflow-step-deps";
        deps.textContent = "Requires: " + step.depends_on.join(", ");
        card.append(deps);
      }
      let nextStatus = "";
      let actionLabel = "";
      if (step.status === "pending") {
        if (step.depends_on.every((id) => completedIds.has(id))) {
          nextStatus = "in_progress";
          actionLabel = "Start step";
        } else {
          actionLabel = "Waiting for prerequisites";
        }
      } else if (step.status === "in_progress") {
        nextStatus = "completed";
        actionLabel = "Mark complete";
      } else if (step.status === "blocked") {
        nextStatus = "pending";
        actionLabel = "Reset step";
      }
      if (actionLabel) {
        const action = document.createElement("button");
        action.type = "button";
        action.className = "workflow-step-action";
        action.textContent = actionLabel;
        action.disabled = !nextStatus;
        if (nextStatus) {
          action.addEventListener("click", () => transitionStep(workflow.id, step.id, nextStatus));
        }
        card.append(action);
      }
      steps.append(card);
    });
    detail.append(header, progressLabel, progress, steps);
  }

  function renderMemoryResults(results) {
    const container = $("#memory-results");
    container.replaceChildren();
    if (!results.length) {
      const empty = document.createElement("p");
      empty.className = "workflow-list-empty";
      empty.textContent = "No matching saved messages found.";
      container.append(empty);
      return;
    }
    results.forEach((item) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "memory-result";
      const role = document.createElement("strong");
      role.textContent = item.role === "user" ? "Your earlier message" : "Earlier GAIA response";
      const content = document.createElement("span");
      content.textContent = item.content;
      const metadata = document.createElement("small");
      const date = new Date(item.created_at);
      metadata.textContent = (Number.isNaN(date.getTime()) ? "" : date.toLocaleDateString()) + " · open session";
      button.append(role, content, metadata);
      button.addEventListener("click", () => loadSession(item.session_id));
      container.append(button);
    });
  }

  async function refreshOverview() {
    const [overview, sessionData, workflowData] = await Promise.all([
      api("/api/overview"), api("/api/sessions"), api("/api/workflows")
    ]);
    $("#metric-sessions").textContent = overview.sessions;
    $("#metric-messages").textContent = overview.messages;
    $("#metric-workflows").textContent = overview.workflows || 0;
    state.sessions = sessionData.sessions || [];
    state.workflows = workflowData.workflows || [];
    renderSessions();
    renderWorkflowList();
    const remote = overview.mode === "remote";
    $("#mode-pill").classList.toggle("remote", remote);
    $("#mode-pill").replaceChildren();
    const dot = document.createElement("span");
    dot.className = "mode-dot";
    $("#mode-pill").append(dot, document.createTextNode(remote ? "MODEL CONNECTED" : "LOCAL MODE"));
    $("#runtime-mode").textContent = remote ? "Model-assisted" : "Local reasoning";
    $("#runtime-status").textContent = remote ? "Provider configured" : "Memory and tools ready";
    $("#connection-label").textContent = "Runtime online";
    $("#connection-detail").textContent = remote ? "Model adapter ready" : "Local workspace ready";
    $("#connection-orb").classList.remove("offline");
    if (state.workflowId) {
      const selected = state.workflows.find((workflow) => workflow.id === state.workflowId);
      if (selected) renderWorkflowDetail(selected);
    }
  }

  async function refreshAudit() {
    const data = await api("/api/audit?limit=8");
    const list = $("#audit-list");
    list.replaceChildren();
    if (!data.events.length) {
      const empty = document.createElement("p");
      empty.className = "workflow-list-empty";
      empty.textContent = "No recorded activity.";
      list.append(empty);
      return;
    }
    data.events.forEach((event) => {
      const item = document.createElement("div");
      item.className = "audit-event";
      const name = document.createElement("strong");
      name.textContent = event.event_type.replaceAll(".", " · ");
      const time = document.createElement("small");
      const date = new Date(event.created_at);
      time.textContent = Number.isNaN(date.getTime()) ? "" : date.toLocaleString();
      item.append(name, time);
      list.append(item);
    });
  }

  async function loadWorkflow(workflowId) {
    try {
      const data = await api("/api/workflows/" + encodeURIComponent(workflowId));
      state.workflowId = workflowId;
      renderWorkflowDetail(data.workflow);
      renderWorkflowList();
    } catch (error) { toast(error.message); }
  }

  async function transitionStep(workflowId, stepId, status) {
    try {
      await api("/api/workflows/" + encodeURIComponent(workflowId) + "/steps/" + encodeURIComponent(stepId), {
        method: "POST", body: JSON.stringify({ status })
      });
      await refreshOverview();
      await refreshAudit();
      await loadWorkflow(workflowId);
      toast("Workflow step updated.");
    } catch (error) { toast(error.message); }
  }

  async function createWorkflow(objective) {
    const data = await api("/api/workflows/from-message", {
      method: "POST", body: JSON.stringify({ message: objective })
    });
    state.workflowId = data.workflow.id;
    await refreshOverview();
    await loadWorkflow(data.workflow.id);
    await refreshAudit();
    toast("Workflow plan created. Start the first step when ready.");
  }

  async function searchMemory(query) {
    const url = "/api/memory/search?q=" + encodeURIComponent(query) + "&limit=6";
    const data = await api(url);
    renderMemoryResults(data.results || []);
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

  async function deleteSession(sessionId) {
    const confirmed = window.confirm(
      "Delete this conversation, its messages, memory search entries, and session-scoped audit events? This cannot be undone."
    );
    if (!confirmed) return;
    try {
      await api("/api/sessions/" + encodeURIComponent(sessionId), { method: "DELETE" });
      if (state.sessionId === sessionId) {
        state.sessionId = null;
        $("#message-stream").replaceChildren();
        $("#conversation-panel").hidden = true;
        $("#welcome-panel").hidden = false;
        $("#plan-panel").hidden = true;
        $("#current-title").textContent = "New conversation";
      }
      await refreshOverview();
      await refreshAudit();
      toast("Conversation and its stored messages were deleted.");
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
      updateComposerMetrics();
      showThinking();
      const result = await api("/api/sessions/" + encodeURIComponent(state.sessionId) + "/messages", {
        method: "POST", body: JSON.stringify({ message: content })
      });
      $("#thinking-indicator")?.remove();
      addMessage("assistant", result.response);
      renderPlan(result.plan, result.memories_used || 0);
      $("#current-title").textContent = result.session.title || "Conversation";
      await refreshOverview();
      await refreshAudit();
    } catch (error) {
      $("#thinking-indicator")?.remove();
      toast(error.message);
      if ($("#message-stream").lastElementChild?.classList.contains("user")) {
        addMessage("assistant", "I could not complete that request: " + error.message);
      }
    } finally {
      setBusy(false);
      $("#message-input").focus();
    }
  }

  async function calculate(expression) {
    const result = await api("/api/tools/calculator", { method: "POST", body: JSON.stringify({ expression }) });
    $("#calculator-result").textContent = "Result: " + result.result;
  }

  async function getTime() {
    const result = await api("/api/tools/get_current_time", { method: "POST", body: "{}" });
    $("#time-result").textContent = result.utc;
  }

  function updateLocalClock() {
    const now = new Date();
    $("#local-clock").textContent = now.toLocaleTimeString([], {
      hour: "2-digit", minute: "2-digit", second: "2-digit"
    });
    $("#local-date").textContent = now.toLocaleDateString([], {
      weekday: "short", month: "short", day: "numeric"
    });
  }

  function updateComposerMetrics() {
    const input = $("#message-input");
    const counter = $("#message-counter");
    const length = input.value.length;
    counter.textContent = length.toLocaleString() + " / 8,000";
    counter.classList.toggle("near-limit", length >= 7_200);
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 180) + "px";
  }

  async function copyResponse(content, button) {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("Clipboard API unavailable");
      await navigator.clipboard.writeText(content);
      button.textContent = "Copied";
      toast("Response copied to clipboard.");
      window.setTimeout(() => { button.textContent = "Copy"; }, 1400);
    } catch {
      toast("Clipboard access is unavailable. Select the response text to copy it.");
    }
  }

  async function initialize() {
    try {
      await api("/api/health");
      await refreshOverview();
      await refreshAudit();
    } catch (error) {
      $("#connection-label").textContent = "Connection issue";
      $("#connection-detail").textContent = "Check server or access token";
      $("#connection-orb").classList.add("offline");
      if (error.message.includes("Authentication")) openSettings();
      else toast(error.message);
    }
  }

  $("#composer").addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage($("#message-input").value);
  });
  $("#message-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      $("#composer").requestSubmit();
    }
  });
  $("#new-session").addEventListener("click", newSession);
  $("#cycle-accent").addEventListener("click", cycleAccentPalette);
  $("#session-filter").addEventListener("input", (event) => {
    state.sessionFilter = event.target.value || "";
    renderSessions();
  });
  $("#message-input").addEventListener("input", updateComposerMetrics);
  $("#refresh-sessions").addEventListener("click", () => refreshOverview().catch((error) => toast(error.message)));
  $("#open-settings").addEventListener("click", openSettings);
  $("#open-help").addEventListener("click", () => sendMessage("Help me understand GAIA's capabilities and current runtime mode."));
  $("[data-close-modal]").addEventListener("click", () => { $("#settings-modal").hidden = true; });
  $("#save-token").addEventListener("click", async () => {
    const value = $("#api-token").value.trim();
    if (value) sessionStorage.setItem(tokenKey, value);
    else sessionStorage.removeItem(tokenKey);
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
    try { await calculate(input.value); }
    catch (error) { $("#calculator-result").textContent = error.message; }
  });
  $("#get-time").addEventListener("click", () => getTime().catch((error) => { $("#time-result").textContent = error.message; }));
  $("#workflow-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = $("#workflow-objective");
    try {
      await createWorkflow(input.value.trim());
      input.value = "";
    } catch (error) { toast(error.message); }
  });
  $("#memory-search-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try { await searchMemory($("#memory-query").value.trim()); }
    catch (error) { toast(error.message); }
  });
  $("#refresh-audit").addEventListener("click", () => refreshAudit().catch((error) => toast(error.message)));
  document.querySelectorAll("[data-prompt]").forEach((button) => {
    button.addEventListener("click", () => sendMessage(button.dataset.prompt));
  });
  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      newSession();
    }
    const target = event.target;
    const isTyping = target instanceof HTMLElement
      && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
    if (event.key === "/" && !isTyping) {
      const filter = $("#session-filter");
      if (filter && filter.offsetParent !== null) {
        event.preventDefault();
        filter.focus();
      }
    }
    if (event.key === "Escape") $("#settings-modal").hidden = true;
  });
  initializeAccentPalette();
  updateComposerMetrics();
  updateLocalClock();
  window.setInterval(updateLocalClock, 1000);
  initialize();
})();

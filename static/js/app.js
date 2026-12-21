// 学习助手 Agent 前端：会话恢复、模板切换、问答与工具过程展示。
"use strict";

const state = { sessionId: null };

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

async function api(path, options) {
  const resp = await fetch(path, options);
  if (!resp.ok) {
    let msg = "请求失败";
    try {
      const body = await resp.json();
      msg = body.message || msg;
    } catch (err) { /* 使用默认错误提示 */ }
    throw new Error(msg);
  }
  return resp;
}

async function apiJson(path, options) {
  const body = await (await api(path, options)).json();
  return body.data;
}

function setStatus(text) {
  document.getElementById("statusText").textContent = text || "";
}

async function loadTemplates() {
  const data = await apiJson("/api/templates");
  const select = document.getElementById("templateSelect");
  select.innerHTML = "";
  (data.items || []).forEach((tpl) => {
    const opt = document.createElement("option");
    opt.value = tpl.template_id;
    opt.textContent = tpl.name;
    opt.selected = Boolean(tpl.is_default);
    select.appendChild(opt);
  });
}

async function loadSessions() {
  const data = await apiJson("/api/sessions");
  const select = document.getElementById("sessionSelect");
  select.innerHTML = "";
  (data.items || []).forEach((session) => {
    const opt = document.createElement("option");
    opt.value = session.session_id;
    opt.textContent = session.title || "(新会话)";
    opt.selected = session.session_id === state.sessionId;
    select.appendChild(opt);
  });
  return data.items || [];
}

function appendMessage(role, content) {
  const area = document.getElementById("chatArea");
  const wrapper = document.createElement("div");
  wrapper.className = "msg msg-" + role;
  const roleLabel = role === "user" ? "我" : "学习助手";
  wrapper.innerHTML =
    '<div class="msg-role">' + escapeHtml(roleLabel) + "</div>" +
    '<div class="msg-content">' + escapeHtml(content) + "</div>";
  area.appendChild(wrapper);
  area.scrollTop = area.scrollHeight;
  return wrapper;
}

function appendProcess(wrapper, thinking, toolCalls) {
  const hasThinking = thinking && thinking.length > 0;
  const hasToolCalls = toolCalls && toolCalls.length > 0;
  if (!hasThinking && !hasToolCalls) return;
  const box = document.createElement("div");
  box.className = "process";
  let html = "";
  if (hasThinking) {
    html += '<div class="thought"><strong>决策过程：</strong><ul>' +
      thinking.map((t) => "<li>" + escapeHtml(t) + "</li>").join("") + "</ul></div>";
  }
  if (hasToolCalls) {
    html += '<div class="toolcalls"><strong>工具调用记录：</strong><ul>' +
      toolCalls.map((tc) =>
        "<li>" + escapeHtml(tc.tool_name) + "(" + escapeHtml(JSON.stringify(tc.arguments)) +
        ") → " + escapeHtml(tc.result == null ? "无结果" : tc.result) +
        " [" + escapeHtml(tc.status) + ", " + escapeHtml(tc.duration_ms || 0) + "ms]</li>"
      ).join("") + "</ul></div>";
  }
  box.innerHTML = html;
  wrapper.appendChild(box);
}

async function openSession(sessionId) {
  const data = await apiJson("/api/sessions/" + encodeURIComponent(sessionId));
  state.sessionId = sessionId;
  document.getElementById("sessionId").textContent = sessionId;
  document.getElementById("sessionSelect").value = sessionId;
  if (data.bound_template_id) {
    document.getElementById("templateSelect").value = data.bound_template_id;
  }
  document.getElementById("chatArea").innerHTML = "";
  let pendingTools = [];
  (data.messages || []).forEach((message) => {
    if (message.role === "tool" && message.tool_call) {
      pendingTools.push(message.tool_call);
    } else if (message.role === "user" || message.role === "assistant") {
      const wrapper = appendMessage(message.role, message.content);
      if (message.role === "assistant" && pendingTools.length) {
        appendProcess(wrapper, [], pendingTools);
        pendingTools = [];
      }
    }
  });
  setStatus("");
}

async function createSession() {
  const data = await apiJson("/api/sessions", { method: "POST" });
  state.sessionId = data.session_id;
  document.getElementById("sessionId").textContent = data.session_id;
  document.getElementById("chatArea").innerHTML = "";
  await loadSessions();
  setStatus("");
}

async function sendQuestion() {
  const input = document.getElementById("questionInput");
  const message = input.value.trim();
  if (!message) {
    setStatus("请输入问题内容");
    return;
  }
  if (!state.sessionId) await createSession();
  appendMessage("user", message);
  input.value = "";
  setStatus("思考中...");
  const sendBtn = document.getElementById("sendBtn");
  sendBtn.disabled = true;
  try {
    const data = await apiJson("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: state.sessionId,
        message: message,
        template_id: document.getElementById("templateSelect").value,
        stream: false
      })
    });
    const wrapper = appendMessage("assistant", data.answer);
    appendProcess(wrapper, data.thinking, data.tool_calls);
    await loadSessions();
    setStatus("");
  } catch (err) {
    setStatus("请求失败：" + err.message);
  } finally {
    sendBtn.disabled = false;
  }
}

async function clearHistory() {
  if (!state.sessionId) return;
  try {
    await api("/api/sessions/" + state.sessionId + "/messages", { method: "DELETE" });
    document.getElementById("chatArea").innerHTML = "";
    setStatus("历史已清空");
  } catch (err) {
    setStatus("清空失败：" + err.message);
  }
}

async function switchTemplate() {
  if (!state.sessionId) return;
  const templateId = document.getElementById("templateSelect").value;
  try {
    await apiJson("/api/sessions/" + state.sessionId + "/template", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ template_id: templateId })
    });
    setStatus("提示词模板已切换");
  } catch (err) {
    setStatus("模板切换失败：" + err.message);
  }
}

async function exportSession() {
  if (!state.sessionId) return;
  try {
    const resp = await fetch("/api/sessions/" + state.sessionId + "/export", { method: "POST" });
    if (!resp.ok) {
      let msg = "导出失败";
      try { msg = (await resp.json()).message || msg; } catch (err) { /* 忽略 */ }
      throw new Error(msg);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    const disposition = resp.headers.get("Content-Disposition") || "";
    const match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
    link.download = match ? decodeURIComponent(match[1]) : "会话导出.md";
    link.click();
    URL.revokeObjectURL(url);
    setStatus("导出成功");
  } catch (err) {
    setStatus("导出失败：" + err.message);
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  document.getElementById("sendBtn").addEventListener("click", sendQuestion);
  document.getElementById("newSessionBtn").addEventListener("click", createSession);
  document.getElementById("clearBtn").addEventListener("click", clearHistory);
  document.getElementById("exportBtn").addEventListener("click", exportSession);
  document.getElementById("templateSelect").addEventListener("change", switchTemplate);
  document.getElementById("sessionSelect").addEventListener("change", (event) => openSession(event.target.value));
  document.getElementById("questionInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendQuestion();
    }
  });
  try {
    await loadTemplates();
    const sessions = await loadSessions();
    if (sessions.length) await openSession(sessions[0].session_id);
    else await createSession();
  } catch (err) {
    setStatus("初始化失败：" + err.message);
  }
});

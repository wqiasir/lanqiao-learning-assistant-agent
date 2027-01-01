"use strict";

const state = { sessionId: null, attachment: null, templates: [], templateEditingId: null, apiConfigDirty: false, serverApiKeyMask: "", apiConfigSnapshot: null };
const $ = (id) => document.getElementById(id);
function escapeHtml(text) { const div = document.createElement("div"); div.textContent = text == null ? "" : String(text); return div.innerHTML; }
async function api(path, options) {
  const resp = await fetch(path, options);
  if (!resp.ok) { let msg = "请求失败"; try { const body = await resp.json(); msg = body.message || body.detail || msg; } catch (_) {} throw new Error(msg); }
  return resp;
}
async function apiJson(path, options) { return (await (await api(path, options)).json()).data; }
function setStatus(text) { $("statusText").textContent = text || ""; }
function closeSidebar() { $("sidebar").classList.remove("open"); $("sidebarBackdrop").classList.remove("show"); }
function getApiConfig() { return { base_url: $("apiBaseUrl").value.trim(), model: $("apiModel").value.trim(), api_key: $("apiKey").value.trim() }; }
function snapshotApiConfig() { return getApiConfig(); }
function restoreApiConfig() {
  const snap = state.apiConfigSnapshot; if (!snap) return;
  $("apiBaseUrl").value = snap.base_url; $("apiModel").value = snap.model; $("apiKey").value = snap.api_key;
}
function buildApiConfigPayload() {
  if (!state.apiConfigDirty) return null;
  const base_url = $("apiBaseUrl").value.trim();
  const model = $("apiModel").value.trim();
  let api_key = $("apiKey").value.trim();
  if (api_key && api_key === state.serverApiKeyMask) api_key = "";
  if (!(base_url || model || api_key)) return null;
  return { base_url, model, api_key };
}
function onApiConfigEdit(event) {
  if (state.apiConfigDirty) return;
  const proceed = window.confirm("该配置仅临时生效，若要永久生效请配置 .env 文件，是否继续修改？");
  if (!proceed) { restoreApiConfig(); if (event && event.target) event.target.blur(); return; }
  state.apiConfigDirty = true;
}
async function loadApiConfig() {
  let local = null;
  try { local = JSON.parse(localStorage.getItem("learningAssistantApi") || "null"); } catch (_) { local = null; }
  if (local && (local.base_url || local.model || local.api_key)) {
    state.apiConfigDirty = true;
    $("apiBaseUrl").value = local.base_url || "";
    $("apiModel").value = local.model || "";
    $("apiKey").value = local.api_key || "";
  } else {
    try {
      const cfg = await apiJson("/api/config");
      state.serverApiKeyMask = cfg.api_key_masked || "";
      $("apiBaseUrl").value = cfg.base_url || "";
      $("apiModel").value = cfg.model || "";
      $("apiKey").value = cfg.api_key_masked || "";
    } catch (_) {}
  }
  state.apiConfigSnapshot = snapshotApiConfig();
}
function saveApiConfig() {
  const api_key = ($("apiKey").value.trim() === state.serverApiKeyMask) ? "" : $("apiKey").value.trim();
  const config = { base_url: $("apiBaseUrl").value.trim(), model: $("apiModel").value.trim(), api_key };
  localStorage.setItem("learningAssistantApi", JSON.stringify(config));
  state.apiConfigSnapshot = snapshotApiConfig();
  setStatus("API 配置已保存（仅本浏览器临时生效，永久生效请配置 .env）");
}
async function loadTemplates() {
  const data = await apiJson("/api/templates"); const select = $("templateSelect"); select.innerHTML = "";
  (data.items || []).forEach((tpl) => { const opt = document.createElement("option"); opt.value = tpl.template_id; opt.textContent = tpl.name; opt.selected = Boolean(tpl.is_default); select.appendChild(opt); });
}
async function loadSessions() {
  const data = await apiJson("/api/sessions"); const items = data.items || []; const list = $("sessionList"); list.innerHTML = ""; $("sessionCount").textContent = items.length;
  if (!items.length) list.innerHTML = '<div class="empty-history">还没有对话记录</div>';
  items.forEach((session) => {
    const row = document.createElement("div"); row.className = "session-row" + (session.session_id === state.sessionId ? " active" : "");
    const button = document.createElement("button"); button.className = "session-item"; button.textContent = (session.pinned ? "📌 " : "") + (session.title || "新会话"); button.title = session.title || "新会话"; button.onclick = () => openSession(session.session_id);
    const remove = document.createElement("button"); remove.className = "delete-session"; remove.textContent = "×"; remove.title = "删除会话"; remove.setAttribute("aria-label", "删除会话：" + button.textContent); remove.onclick = (event) => { event.stopPropagation(); deleteSession(session.session_id, button.textContent); };
    row.append(button, remove); row.oncontextmenu = (event) => showSessionMenu(event, session); list.appendChild(row);
  });
  return items;
}
function getUserPrompt(wrapper) {
  return wrapper.dataset.prompt || wrapper.querySelector(".msg-content")?.textContent || "";
}
async function copyTextToClipboard(text) {
  if (navigator.clipboard?.writeText) { await navigator.clipboard.writeText(text); return; }
  const helper = document.createElement("textarea");
  helper.value = text; helper.style.position = "fixed"; helper.style.opacity = "0";
  document.body.appendChild(helper); helper.select();
  const copied = document.execCommand("copy"); helper.remove();
  if (!copied) throw new Error("copy failed");
}
async function copyUserPrompt(wrapper) {
  const prompt = getUserPrompt(wrapper);
  if (!prompt) return;
  try { await copyTextToClipboard(prompt); setStatus("提示已复制"); }
  catch (_) { setStatus("复制失败，请手动选择文本复制"); }
}
const codeCopyIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="10" height="10" rx="2"></rect><path d="M15 9V7a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"></path></svg>';
const codeCopiedIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 4 4L19 6"></path></svg>';
async function copyCodeBlock(button) {
  const code = button.closest("pre")?.querySelector("code");
  if (!code) return;
  try {
    await copyTextToClipboard(code.textContent || "");
    window.clearTimeout(button.copyTimer);
    button.innerHTML = codeCopiedIcon; button.classList.add("copied");
    button.title = "已复制"; button.setAttribute("aria-label", "代码已复制");
    setStatus("代码已复制");
    button.copyTimer = window.setTimeout(() => {
      button.innerHTML = codeCopyIcon; button.classList.remove("copied");
      button.title = "复制代码"; button.setAttribute("aria-label", "复制代码");
    }, 1600);
  } catch (_) { setStatus("代码复制失败，请手动选择复制"); }
}
function enhanceCodeBlocks(container) {
  container.querySelectorAll("pre.md-pre").forEach((pre) => {
    if (pre.querySelector(".code-copy-btn")) return;
    const button = document.createElement("button");
    button.type = "button"; button.className = "code-copy-btn";
    button.innerHTML = codeCopyIcon; button.title = "复制代码"; button.setAttribute("aria-label", "复制代码");
    button.addEventListener("click", () => copyCodeBlock(button));
    pre.appendChild(button);
  });
}
function modifyUserPrompt(wrapper) {
  const prompt = getUserPrompt(wrapper);
  const input = $("questionInput");
  if (!prompt) return;
  if (input.value.trim() && input.value !== prompt && !window.confirm("用这条提示替换输入框中的现有内容吗？")) return;
  input.value = prompt;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.focus(); input.setSelectionRange(input.value.length, input.value.length);
  input.scrollIntoView({ behavior: "smooth", block: "nearest" });
  setStatus("已载入提示，可修改后重新发送");
}
function appendMessage(role, content) {
  $("welcome")?.remove(); const area = $("chatArea"); const wrapper = document.createElement("div"); wrapper.className = "msg msg-" + role;
  const avatar = role === "assistant" ? '<div class="avatar">AI</div>' : ""; const roleLabel = role === "user" ? "我" : "学习助手";
  const isMarkdown = role === "assistant" && typeof window.renderMarkdown === "function";
  const bodyHtml = isMarkdown ? window.renderMarkdown(content) : escapeHtml(content);
  const contentClass = "msg-content" + (isMarkdown ? " msg-md" : "");
  wrapper.innerHTML = avatar + '<div class="msg-body"><div class="msg-role">' + roleLabel + '</div><div class="' + contentClass + '">' + bodyHtml + "</div></div>";
  if (role === "user") {
    wrapper.dataset.prompt = content;
    const actions = document.createElement("div"); actions.className = "msg-actions";
    const copyIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="10" height="10" rx="2"></rect><path d="M15 9V7a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"></path></svg>';
    const editIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"></path><path d="m15 5 4 4"></path></svg>';
    [["复制提示", "复制这条提示", copyUserPrompt, copyIcon], ["修改提示", "修改并重新发送", modifyUserPrompt, editIcon]].forEach(([label, title, handler, icon]) => {
      const button = document.createElement("button"); button.type = "button"; button.className = "msg-action";
      button.innerHTML = icon; button.title = title; button.setAttribute("aria-label", title);
      button.addEventListener("click", () => handler(wrapper)); actions.appendChild(button);
    });
    wrapper.querySelector(".msg-body").appendChild(actions);
  }
  if (isMarkdown) enhanceCodeBlocks(wrapper);
  area.appendChild(wrapper); area.scrollTop = area.scrollHeight; return wrapper;
}
let selectedQuote = "";
function hideQuoteSelection() {
  selectedQuote = "";
  $("quoteSelectionBtn").hidden = true;
}
function showQuoteSelection() {
  const selection = window.getSelection();
  if (!selection || selection.isCollapsed || !selection.rangeCount) { hideQuoteSelection(); return; }
  const text = selection.toString().trim();
  const range = selection.getRangeAt(0);
  const container = range.commonAncestorContainer;
  const element = container.nodeType === 1 ? container : container.parentElement;
  if (!text || !element || !element.closest("#chatArea .msg-content")) { hideQuoteSelection(); return; }
  const button = $("quoteSelectionBtn");
  const rect = range.getBoundingClientRect();
  selectedQuote = text;
  button.hidden = false;
  const width = button.offsetWidth || 76;
  const height = button.offsetHeight || 34;
  const center = rect.left + rect.width / 2;
  const left = Math.max(width / 2 + 8, Math.min(window.innerWidth - width / 2 - 8, center));
  const above = rect.top - height - 10;
  const top = above >= 8 ? above : Math.min(window.innerHeight - height - 8, rect.bottom + 10);
  button.style.left = left + "px";
  button.style.top = Math.max(8, top) + "px";
}
function quoteSelectedText() {
  if (!selectedQuote) return;
  const quote = selectedQuote.split(/\r?\n/).map((line) => "> " + line).join("\n");
  const input = $("questionInput");
  const existing = input.value;
  const separator = !existing || existing.endsWith("\n\n") ? "" : existing.endsWith("\n") ? "\n" : "\n\n";
  input.value = existing + separator + quote + "\n\n";
  input.dispatchEvent(new Event("input", { bubbles: true }));
  hideQuoteSelection();
  window.getSelection()?.removeAllRanges();
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
  input.scrollIntoView({ behavior: "smooth", block: "nearest" });
  setStatus("已添加引用，请继续输入问题");
}
function initQuoteSelection() {
  const button = $("quoteSelectionBtn");
  document.addEventListener("mouseup", (event) => {
    if (event.button !== 0 || event.target.closest?.("#quoteSelectionBtn")) return;
    window.setTimeout(showQuoteSelection, 0);
  });
  document.addEventListener("mousedown", (event) => {
    if (!event.target.closest?.("#quoteSelectionBtn")) hideQuoteSelection();
  });
  button.addEventListener("mousedown", (event) => event.preventDefault());
  button.addEventListener("click", quoteSelectedText);
  document.addEventListener("scroll", hideQuoteSelection, true);
  window.addEventListener("resize", hideQuoteSelection);
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") hideQuoteSelection(); });
}

function appendProcess(wrapper, thinking, toolCalls) {
  if (!(thinking && thinking.length) && !(toolCalls && toolCalls.length)) return;
  const box = document.createElement("div"); box.className = "process"; let html = "";
  if (thinking && thinking.length) html += '<div class="thought"><strong>决策过程：</strong><ul>' + thinking.map((t) => "<li>" + escapeHtml(t) + "</li>").join("") + "</ul></div>";
  if (toolCalls && toolCalls.length) html += '<div><strong>工具调用记录：</strong><ul>' + toolCalls.map((tc) => "<li>" + escapeHtml(tc.tool_name) + " → " + escapeHtml(tc.result == null ? "无结果" : tc.result) + " [" + escapeHtml(tc.duration_ms || 0) + "ms]</li>").join("") + "</ul></div>";
  box.innerHTML = html; wrapper.querySelector(".msg-body").appendChild(box);
}
async function openSession(sessionId) {
  const data = await apiJson("/api/sessions/" + encodeURIComponent(sessionId)); state.sessionId = sessionId; removeAttachment();
  $("sessionId").textContent = sessionId; $("chatTitle").textContent = data.title || "学习对话"; if (data.bound_template_id) $("templateSelect").value = data.bound_template_id;
  $("chatArea").innerHTML = ""; let pendingTools = [];
  (data.messages || []).forEach((message) => { if (message.role === "tool" && message.tool_call) pendingTools.push(message.tool_call); else if (["user", "assistant"].includes(message.role)) { const wrapper = appendMessage(message.role, message.content); if (message.role === "assistant" && pendingTools.length) { appendProcess(wrapper, [], pendingTools); pendingTools = []; } } });
  if (!(data.messages || []).length) $("chatArea").innerHTML = '<div class="welcome" id="welcome"><div class="welcome-icon">✦</div><h2>今天想学点什么？</h2><p>输入问题，或上传 PDF 让我帮你阅读、总结和答疑。</p></div>';
  await loadSessions(); setStatus(""); closeSidebar();
}
let menuSession = null;
function hideSessionMenu() { $("sessionMenu").hidden = true; menuSession = null; }
function showSessionMenu(event, session) {
  event.preventDefault(); event.stopPropagation(); menuSession = session;
  const menu = $("sessionMenu"); $("pinMenuItem").textContent = session.pinned ? "取消置顶" : "置顶对话"; menu.hidden = false;
  const left = Math.min(event.clientX, window.innerWidth - menu.offsetWidth - 8); const top = Math.min(event.clientY, window.innerHeight - menu.offsetHeight - 8);
  menu.style.left = Math.max(8, left) + "px"; menu.style.top = Math.max(8, top) + "px";
}
async function renameSession(session) {
  hideSessionMenu(); const title = window.prompt("请输入新的对话名称", session.title || "新会话"); if (title === null || !title.trim()) return;
  try { const data = await apiJson("/api/sessions/" + encodeURIComponent(session.session_id) + "/title", { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title: title.trim() }) }); if (state.sessionId === session.session_id) $("chatTitle").textContent = data.title; await loadSessions(); setStatus("对话已重命名"); }
  catch (err) { setStatus("重命名失败：" + err.message); }
}
async function togglePin(session) {
  hideSessionMenu();
  try { await apiJson("/api/sessions/" + encodeURIComponent(session.session_id) + "/pin", { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pinned: !session.pinned }) }); await loadSessions(); setStatus(session.pinned ? "已取消置顶" : "对话已置顶"); }
  catch (err) { setStatus("操作失败：" + err.message); }
}

async function deleteSession(sessionId, title) {
  if (!window.confirm('确定删除会话“' + title + '”吗？删除后无法恢复。')) return;
  try {
    await api("/api/sessions/" + encodeURIComponent(sessionId), { method: "DELETE" });
    const sessions = await loadSessions();
    if (state.sessionId === sessionId) {
      if (sessions.length) await openSession(sessions[0].session_id);
      else { state.sessionId = null; removeAttachment(); $("sessionId").textContent = "未创建"; $("chatTitle").textContent = "新会话"; $("chatArea").innerHTML = '<div class="welcome" id="welcome"><div class="welcome-icon">✦</div><h2>今天想学点什么？</h2><p>输入问题，或上传 PDF 让我帮你阅读、总结和答疑。</p></div>'; }
    }
    setStatus("会话已删除");
  } catch (err) { setStatus("删除失败：" + err.message); }
}

async function createSession() { const data = await apiJson("/api/sessions", { method: "POST" }); await openSession(data.session_id); }
function removeAttachment() { state.attachment = null; $("pdfInput").value = ""; $("attachmentPreview").hidden = true; }
async function uploadPdf(file) {
  if (!file) return;
  if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) { setStatus("请选择 PDF 文件"); return; }
  if (file.size > 10 * 1024 * 1024) { setStatus("PDF 不能超过 10 MB"); return; }
  const form = new FormData(); form.append("file", file); $("attachBtn").disabled = true; setStatus("正在解析 PDF...");
  try { const data = await apiJson("/api/files/pdf", { method: "POST", body: form }); state.attachment = data; $("attachmentName").textContent = data.filename; $("attachmentInfo").textContent = data.pages + " 页 · " + data.characters.toLocaleString() + " 字 · 仅用于下一条消息"; $("attachmentPreview").hidden = false; setStatus("PDF 已就绪"); }
  catch (err) { removeAttachment(); setStatus("PDF 解析失败：" + err.message); }
  finally { $("attachBtn").disabled = false; }
}
function upsertProcess(wrapper, thinking, toolCalls) {
  let box = wrapper.querySelector(".process");
  if (!box) { box = document.createElement("div"); box.className = "process"; wrapper.querySelector(".msg-body").appendChild(box); }
  let html = "";
  if (thinking && thinking.length) html += '<div class="thought"><strong>决策过程：</strong><ul>' + thinking.map((t) => "<li>" + escapeHtml(t) + "</li>").join("") + "</ul></div>";
  if (toolCalls && toolCalls.length) html += '<div><strong>工具调用记录：</strong><ul>' + toolCalls.map((tc) => "<li>" + escapeHtml(tc.tool_name) + " → " + escapeHtml(tc.result == null ? "无结果" : tc.result) + " [" + escapeHtml(tc.duration_ms || 0) + "ms]</li>").join("") + "</ul></div>";
  box.innerHTML = html;
}
function parseSseBlock(raw) {
  let event = "message"; const dataLines = [];
  raw.split("\n").forEach((line) => {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  });
  if (!dataLines.length) return null;
  try { return { event, data: JSON.parse(dataLines.join("\n")) }; } catch (_) { return null; }
}
async function streamChat(sessionId, message, attachment) {
  const config = buildApiConfigPayload();
  const payload = { session_id: sessionId, message, template_id: $("templateSelect").value, stream: true, document_context: attachment ? { filename: attachment.filename, content: attachment.text } : null };
  if (config) payload.api_config = config;
  const resp = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  if (!resp.ok || !resp.body) { let msg = "请求失败"; try { const body = await resp.json(); msg = body.message || body.detail || msg; } catch (_) {} throw new Error(msg); }
  const reader = resp.body.getReader(); const decoder = new TextDecoder("utf-8");
  let buffer = ""; let wrapper = null; let answerText = ""; const thinking = []; const toolCalls = []; let streamError = null;
  const ensureWrapper = () => { if (!wrapper) wrapper = appendMessage("assistant", ""); return wrapper; };
  const renderAnswer = () => { if (!wrapper) return; const target = wrapper.querySelector(".msg-content"); if (target) { target.innerHTML = window.renderMarkdown(answerText); enhanceCodeBlocks(target); } $("chatArea").scrollTop = $("chatArea").scrollHeight; };
  const handle = (evt) => {
    if (evt.event === "thinking") { thinking.push(evt.data.text || ""); ensureWrapper(); upsertProcess(wrapper, thinking, toolCalls); }
    else if (evt.event === "tool_call") { toolCalls.push(evt.data); ensureWrapper(); upsertProcess(wrapper, thinking, toolCalls); }
    else if (evt.event === "answer") { answerText += evt.data.delta || ""; ensureWrapper(); renderAnswer(); }
    else if (evt.event === "error") { streamError = evt.data.message || "未知错误"; }
    else if (evt.event === "done") { if (!wrapper && evt.data.answer) { answerText = evt.data.answer; ensureWrapper(); renderAnswer(); } if (wrapper) upsertProcess(wrapper, evt.data.thinking || thinking, evt.data.tool_calls || toolCalls); }
  };
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index;
    while ((index = buffer.indexOf("\n\n")) >= 0) {
      const raw = buffer.slice(0, index); buffer = buffer.slice(index + 2);
      const evt = parseSseBlock(raw); if (evt) handle(evt);
    }
  }
  if (streamError) throw new Error(streamError);
}
async function sendQuestion() {
  const input = $("questionInput"); const message = input.value.trim() || (state.attachment ? "请总结这份 PDF 的主要内容，并列出关键知识点。" : "");
  if (!message) { setStatus("请输入问题内容或上传 PDF"); return; }
  if (!state.sessionId) await createSession(); const attachment = state.attachment;
  appendMessage("user", message + (attachment ? "\n📎 " + attachment.filename : "")); input.value = ""; input.style.height = "auto"; removeAttachment(); setStatus("思考中..."); $("sendBtn").disabled = true;
  try { await streamChat(state.sessionId, message, attachment); await loadSessions(); setStatus(""); }
  catch (err) { setStatus("请求失败：" + err.message); }
  finally { $("sendBtn").disabled = false; }
}
async function clearHistory() { if (!state.sessionId) return; try { await api("/api/sessions/" + state.sessionId + "/messages", { method: "DELETE" }); await openSession(state.sessionId); setStatus("历史已清空"); } catch (err) { setStatus("清空失败：" + err.message); } }
async function switchTemplate() { if (!state.sessionId) return; try { await apiJson("/api/sessions/" + state.sessionId + "/template", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ template_id: $("templateSelect").value }) }); setStatus("学习模式已切换"); } catch (err) { setStatus("切换失败：" + err.message); } }
async function exportSession(format = "markdown", sessionId = state.sessionId) {
  hideSessionMenu(); if (!sessionId) return;
  try { const resp = await api("/api/sessions/" + encodeURIComponent(sessionId) + "/export?format=" + format, { method: "POST" }); const blob = await resp.blob(); const url = URL.createObjectURL(blob); const link = document.createElement("a"); const disposition = resp.headers.get("Content-Disposition") || ""; const match = disposition.match(/filename\*=UTF-8''([^;]+)/i); link.href = url; link.download = match ? decodeURIComponent(match[1]) : "学习会话." + (format === "markdown" ? "md" : format); link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); setStatus("导出成功"); }
  catch (err) { setStatus("导出失败：" + err.message); }
}

function initTheme() {
  const button = $("themeToggle");
  const apply = (theme) => { document.body.dataset.theme = theme; button.textContent = theme === "dark" ? "☀️ 浅色模式" : "🌙 深色模式"; button.setAttribute("aria-label", button.textContent); localStorage.setItem("learningAssistantTheme", theme); };
  apply(localStorage.getItem("learningAssistantTheme") === "dark" ? "dark" : "light");
  button.onclick = () => apply(document.body.dataset.theme === "dark" ? "light" : "dark");
}

function initSidebarResizer() {
  const sidebar = $("sidebar"); const resizer = $("sidebarResizer"); const defaultWidth = 292;
  const clamp = (width) => Math.max(220, Math.min(520, window.innerWidth - 420, width));
  const setWidth = (width, save = true) => { const value = Math.round(clamp(width)); sidebar.style.width = value + "px"; resizer.setAttribute("aria-valuenow", value); if (save) localStorage.setItem("learningAssistantSidebarWidth", value); };
  const saved = Number(localStorage.getItem("learningAssistantSidebarWidth")); if (saved) setWidth(saved, false);
  resizer.addEventListener("pointerdown", (event) => { if (window.innerWidth <= 760) return; event.preventDefault(); resizer.setPointerCapture(event.pointerId); document.body.classList.add("sidebar-resizing"); });
  resizer.addEventListener("pointermove", (event) => { if (resizer.hasPointerCapture(event.pointerId)) setWidth(event.clientX, false); });
  const stop = (event) => { if (!resizer.hasPointerCapture(event.pointerId)) return; resizer.releasePointerCapture(event.pointerId); document.body.classList.remove("sidebar-resizing"); localStorage.setItem("learningAssistantSidebarWidth", parseInt(sidebar.style.width, 10) || defaultWidth); };
  resizer.addEventListener("pointerup", stop); resizer.addEventListener("pointercancel", stop); resizer.addEventListener("dblclick", () => setWidth(defaultWidth));
  resizer.addEventListener("keydown", (event) => { if (event.key === "ArrowLeft" || event.key === "ArrowRight") { event.preventDefault(); setWidth(sidebar.getBoundingClientRect().width + (event.key === "ArrowLeft" ? -16 : 16)); } });
}

function tplMsg(text, isError) { const el = $("tplMsg"); el.textContent = text || ""; el.style.color = isError ? "#d9534f" : ""; }
function resetTemplateForm() {
  state.templateEditingId = null;
  $("templateFormTitle").textContent = "新增模板";
  $("tplId").value = ""; $("tplId").disabled = false;
  $("tplName").value = ""; $("tplRole").value = "";
  $("tplConstraints").value = ""; $("tplDefault").checked = false;
  tplMsg("");
}
function fillTemplateForm(tpl) {
  state.templateEditingId = tpl.template_id;
  $("templateFormTitle").textContent = "编辑模板：" + tpl.name;
  $("tplId").value = tpl.template_id; $("tplId").disabled = true;
  $("tplName").value = tpl.name || "";
  $("tplRole").value = tpl.role_setting || "";
  $("tplConstraints").value = (tpl.constraints || []).join("\n");
  $("tplDefault").checked = Boolean(tpl.is_default);
  tplMsg("");
}
function renderTemplateList(items) {
  const box = $("templateList"); box.innerHTML = "";
  if (!items.length) { box.innerHTML = '<div class="tpl-empty">暂无模板</div>'; return; }
  items.forEach((tpl) => {
    const row = document.createElement("div"); row.className = "tpl-item";
    const info = document.createElement("div"); info.className = "tpl-item-info";
    const badge = tpl.is_default ? ' <span class="tpl-badge">默认</span>' : "";
    info.innerHTML = "<strong>" + escapeHtml(tpl.name) + "</strong>" + badge + "<small>" + escapeHtml(tpl.template_id) + "</small>";
    const ops = document.createElement("div"); ops.className = "tpl-item-ops";
    const edit = document.createElement("button"); edit.type = "button"; edit.textContent = "编辑";
    edit.onclick = () => fillTemplateForm(tpl);
    const del = document.createElement("button"); del.type = "button"; del.textContent = "删除";
    del.disabled = Boolean(tpl.is_default); del.title = tpl.is_default ? "默认模板不可删除" : "删除模板";
    del.onclick = () => deleteTemplate(tpl);
    ops.append(edit, del); row.append(info, ops); box.appendChild(row);
  });
}
async function loadTemplateList() {
  const data = await apiJson("/api/templates"); const items = data.items || [];
  state.templates = items; renderTemplateList(items); return items;
}
async function openTemplateManager() {
  resetTemplateForm(); $("templateModal").hidden = false;
  try { await loadTemplateList(); } catch (err) { tplMsg("加载模板失败：" + err.message, true); }
}
function closeTemplateManager() { $("templateModal").hidden = true; }
async function saveTemplate(event) {
  event.preventDefault();
  const template_id = state.templateEditingId || $("tplId").value.trim();
  if (!template_id) { tplMsg("请填写模板 ID", true); return; }
  const name = $("tplName").value.trim();
  if (!name) { tplMsg("请填写模板名称", true); return; }
  const role_setting = $("tplRole").value.trim();
  if (!role_setting) { tplMsg("请填写角色设定", true); return; }
  const constraints = $("tplConstraints").value.split("\n").map((line) => line.trim()).filter(Boolean);
  const payload = { template_id, name, role_setting, constraints, is_default: $("tplDefault").checked };
  const editing = Boolean(state.templateEditingId);
  const url = "/api/templates" + (editing ? "/" + encodeURIComponent(template_id) : "");
  const options = { method: editing ? "PUT" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) };
  try {
    await apiJson(url, options);
    await loadTemplates(); await loadTemplateList(); resetTemplateForm(); tplMsg("已保存");
  } catch (err) { tplMsg("保存失败：" + err.message, true); }
}
async function deleteTemplate(tpl) {
  if (!window.confirm('确定删除模板“' + tpl.name + '”吗？')) return;
  try {
    await apiJson("/api/templates/" + encodeURIComponent(tpl.template_id), { method: "DELETE" });
    await loadTemplates(); await loadTemplateList();
    if (state.templateEditingId === tpl.template_id) resetTemplateForm();
    tplMsg("已删除");
  } catch (err) { tplMsg("删除失败：" + err.message, true); }
}

document.addEventListener("DOMContentLoaded", async () => {
  await loadApiConfig(); initTheme(); initSidebarResizer(); initQuoteSelection();
  ["apiBaseUrl", "apiModel", "apiKey"].forEach((id) => $(id).addEventListener("change", onApiConfigEdit));
  $("sessionMenu").addEventListener("click", (event) => { const action = event.target.dataset.action; if (!action || !menuSession) return; const session = { ...menuSession }; if (action === "rename") renameSession(session); else if (action === "pin") togglePin(session); else if (action.startsWith("export-")) exportSession(action.slice(7), session.session_id); });
  document.addEventListener("click", hideSessionMenu); document.addEventListener("scroll", hideSessionMenu, true); window.addEventListener("resize", hideSessionMenu);
  $("sendBtn").onclick = sendQuestion; $("newSessionBtn").onclick = createSession; $("clearBtn").onclick = clearHistory; $("exportBtn").onclick = exportSession; $("templateSelect").onchange = switchTemplate; $("saveSettingsBtn").onclick = saveApiConfig; $("attachBtn").onclick = () => $("pdfInput").click(); $("pdfInput").onchange = (e) => uploadPdf(e.target.files[0]); $("removeAttachment").onclick = removeAttachment;
  $("manageTemplatesBtn").onclick = openTemplateManager;
  $("templateModalClose").onclick = closeTemplateManager;
  $("tplResetBtn").onclick = resetTemplateForm;
  $("templateForm").addEventListener("submit", saveTemplate);
  $("templateModal").addEventListener("click", (event) => { if (event.target === $("templateModal")) closeTemplateManager(); });
  $("settingsToggle").onclick = () => { const open = $("settingsPanel").hidden; $("settingsPanel").hidden = !open; $("settingsToggle").setAttribute("aria-expanded", String(open)); $("settingsArrow").textContent = open ? "⌃" : "⌄"; };
  $("menuBtn").onclick = () => { $("sidebar").classList.add("open"); $("sidebarBackdrop").classList.add("show"); }; $("sidebarBackdrop").onclick = closeSidebar;
  $("questionInput").addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); sendQuestion(); } });
  $("questionInput").addEventListener("input", (event) => { event.target.style.height = "auto"; event.target.style.height = Math.min(event.target.scrollHeight, 150) + "px"; });
  try { await loadTemplates(); const sessions = await loadSessions(); if (sessions.length) await openSession(sessions[0].session_id); } catch (err) { setStatus("初始化失败：" + err.message); }
});

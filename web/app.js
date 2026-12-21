"use strict";
const $ = (id) => document.getElementById(id);
const svg = {
  panel:
    '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M10 4v16"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
  weather:
    '<path d="M5 13a6 6 0 1 1 11-3M10 2V1M3.5 4l1 1M2 10h1M17 4l-1 1M15.5 20H8a4 4 0 1 1 1-8 5.5 5.5 0 0 1 10 1 3.6 3.6 0 1 1 0 7z"/>',
  calculator:
    '<rect x="5" y="2" width="14" height="20" rx="3"/><path d="M8.5 6H16M9 11h.1m3 0h.1m3 0h.1M9 14.5h.1m3 0h.1m3 0v3.5M9 18h.1m3 0h.1"/>',
  todo: '<path d="M20 12v6a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3h8M8 11l4 4 9-10"/>',
  up: '<path d="M12 20V4m-7 7 7-7 7 7"/>',
  arrow: '<path d="M6 18 18 6H7m11 0v11"/>',
  edit: '<path d="m16 4 4 4M3 21l5-1L21 7a2 2 0 0 0 0-3l-1-1a2 2 0 0 0-3 0L4 16z"/>',
  moon: '<path d="M21 13A9 9 0 1 1 11 3a7.5 7.5 0 0 0 10 10Z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M19 5l-1 1M6 18l-1 1"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  sliders:
    '<path d="M3 7h5m4 0h9M3 17h10m4 0h4"/><circle cx="10" cy="7" r="2"/><circle cx="15" cy="17" r="2"/>',
  chat: '<path d="M5 17a3 3 0 0 1-2-3V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3h-8l-5 4Z"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V3H4v12h1"/>',
};
function icon(key, size = 18) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [name, v] of Object.entries({
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    "stroke-width": 1.8,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    "aria-hidden": "true",
  }))
    el.setAttribute(name, v);
  el.innerHTML = svg[key];
  return el;
}
function node(tag, cls = "", text = "") {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  return el;
}
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => el.append(icon(el.dataset.icon)));
const tools = {
  search: [
    "联网搜索",
    "搜索 Python 官方文档",
    "帮我搜索 Python 官方文档，列出链接和主要内容。",
    "Bing · MCP",
  ],
  weather: [
    "天气查询",
    "看看杭州明天天气",
    "杭州明天天气怎么样？需要带伞吗？",
    "Open-Meteo · MCP",
  ],
  calculator: [
    "计算器",
    "计算并记录结果",
    "算一下 18×7，再把结果记到待办。",
    "本地计算",
  ],
  todo: [
    "待办管理",
    "安排周五的工作",
    "帮我记一条待办：周五发周报。",
    "SQLite",
  ],
};
const input = $("input"),
  feed = $("feed");
let sid = "",
  sessions = [],
  current = null,
  pending = new Map(),
  drafts = new Map(),
  noticeTimer;
const mobile = () => matchMedia("(max-width:930px)").matches;
function notice(text) {
  $("notice").textContent = text;
  $("notice").hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => ($("notice").hidden = true), 3200);
}
function showError(text = "") {
  $("error").textContent = text;
  $("error").hidden = !text;
}
function resize() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 165) + "px";
}
function choose(text) {
  input.value = text;
  resize();
  input.focus();
  toggleTools(false);
}
for (const [key, [name, caption, text, provider]] of Object.entries(tools)) {
  for (const menu of [false, true]) {
    const btn = node("button", menu ? "" : "example");
    btn.type = "button";
    const tile = node("span", "tile " + key);
    tile.append(icon(key, 19));
    btn.append(
      tile,
      node("b", "", name),
      node("small", "", menu ? provider : caption),
    );
    if (!menu) {
      const arrow = icon("arrow", 16);
      arrow.classList.add("arrow");
      btn.append(arrow);
    }
    btn.onclick = () => choose(text);
    $(menu ? "toolmenu" : "examples").append(btn);
  }
}
function toggleTools(open) {
  $("toolmenu").hidden = !open;
  $("tools").setAttribute("aria-expanded", open);
}
$("tools").onclick = () => toggleTools($("toolmenu").hidden);
document.addEventListener("click", (e) => {
  if (!e.target.closest("#toolmenu,#tools")) toggleTools(false);
});
function toggleDrawer(open) {
  $("drawer").hidden = !open;
  document.body.classList.toggle("drawing", open);
  $("tasks").setAttribute("aria-expanded", open);
  document.body.classList.remove("browsing");
}
$("tasks").onclick = () => toggleDrawer($("drawer").hidden);
$("close").onclick = $("shade").onclick = () => toggleDrawer(false);
$("add").onclick = () => {
  toggleDrawer(false);
  choose("帮我添加一条待办：");
};
$("open").onclick = () => {
  toggleDrawer(false);
  document.body.classList.remove("compact");
  if (mobile()) document.body.classList.add("browsing");
};
$("collapse").onclick = () => {
  document.body.classList.remove("browsing");
  if (!mobile()) document.body.classList.add("compact");
};
function theme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  $("theme").replaceChildren(icon(dark ? "sun" : "moon"));
  localStorage.setItem("appearance", dark ? "dark" : "light");
}
theme(localStorage.getItem("appearance") === "dark");
$("theme").onclick = () =>
  theme(!document.documentElement.classList.contains("dark"));
async function api(action, args = {}) {
  const response = await fetch("/api", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Mini-Agent": "web" },
    body: JSON.stringify({ action, session: sid, ...args }),
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "请求失败");
  return result;
}
function renderList() {
  const list = $("sessions");
  list.replaceChildren();
  const q = $("filter").value.trim().toLowerCase();
  for (const item of sessions.filter((s) =>
    s.title.toLowerCase().includes(q),
  )) {
    const button = node("button", item.session === sid ? "active" : "");
    button.title = item.title;
    button.append(icon("chat", 16), node("span", "", item.title));
    button.onclick = () => {
      location.hash = item.session;
      document.body.classList.remove("browsing");
    };
    list.append(button);
  }
  if (!list.children.length)
    list.append(
      node("div", "nohistory", q ? "没有匹配的对话" : "暂无历史对话"),
    );
}
async function refresh() {
  const response = await api("list");
  sessions = response.sessions;
  $("model").textContent = response.model || "未配置模型";
  $("model").parentElement.classList.toggle("offline", !response.model);
  if (!response.model)
    showError("请在项目目录配置 .env.local，重启服务后即可发送消息。");
  renderList();
}
$("filter").oninput = renderList;
function showTodos(items) {
  $("count").textContent = items.filter((x) => !x.done).length;
  $("items").replaceChildren();
  if (!items.length)
    $("items").append(node("p", "nohistory", "这个对话里还没有待办"));
  for (const item of items) {
    const row = node("label", "row" + (item.done ? " checked" : ""));
    const check = node("input");
    check.type = "checkbox";
    check.disabled = check.checked = !!item.done;
    check.onchange = async () => {
      const id = sid;
      check.disabled = true;
      try {
        const result = await api("done", { id: item.id });
        if (id === sid) {
          current = result;
          showTodos(result.todos);
        }
      } catch (e) {
        check.disabled = check.checked = false;
        notice(e.message);
      }
    };
    row.append(check, node("span", "", item.text));
    $("items").append(row);
  }
}
function link(href, label) {
  try {
    const url = new URL(href);
    if (!["http:", "https:"].includes(url.protocol)) throw Error();
    const a = node("a", "", label || url.hostname);
    a.href = url.href;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  } catch {
    return node("span", "", label || "");
  }
}
function reply(text) {
  const el = node("div", "answer");
  const pattern =
    /\*\*([^*\n]+)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|`([^`\n]+)`/g;
  let end = 0;
  for (const m of text.matchAll(pattern)) {
    el.append(
      text.slice(end, m.index),
      m[1]
        ? node("b", "", m[1])
        : m[4]
          ? node("code", "", m[4])
          : link(m[3], m[2]),
    );
    end = m.index + m[0].length;
  }
  el.append(text.slice(end));
  return el;
}
const errors = {
  AUTH_ERROR: "模型鉴权失败，请检查密钥",
  RATE_LIMIT: "模型请求受限，请稍后再试",
  TIMEOUT: "模型请求超时",
  HTTP_ERROR: "模型服务暂时不可用",
  INVALID_DECISION: "模型输出格式错误",
  STEP_LIMIT: "已达到本轮步数上限",
  CONTEXT_LIMIT: "上下文过长，请缩短问题",
  BAD_RESPONSE: "模型响应不可用",
};
function addChat(question) {
  feed.append(node("div", "question", question));
  const head = node("div", "bothead");
  const img = node("img");
  img.src = "/mark.svg";
  img.alt = "";
  head.append(img, "Mini-Agent");
  feed.append(head);
}
function renderTurn(turn) {
  addChat(turn.question);
  const sources = node("div", "links");
  const urls = new Set();
  function source(url, title) {
    if (!urls.has(url)) {
      urls.add(url);
      sources.append(link(url, title));
    }
  }
  if (turn.events.length) {
    const detail = node("details");
    const names = turn.events.map(
      (e) => tools[e.call.name]?.[0] || e.call.name,
    );
    detail.append(
      node(
        "summary",
        "",
        names.join(" → ") + " · " + turn.events.length + " 次调用",
      ),
    );
    for (const [i, e] of turn.events.entries()) {
      const output = e.result.data;
      detail.append(
        node(
          "p",
          "",
          i +
            1 +
            ". " +
            names[i] +
            (e.result.ok ? " · 成功" : " · 失败") +
            (e.purpose ? " · " + e.purpose : ""),
        ),
      );
      detail.append(
        node(
          "pre",
          "",
          JSON.stringify(
            {
              参数: e.call.arguments,
              结果: e.result.ok ? output : e.result.message,
            },
            null,
            2,
          ),
        ),
      );
      if (e.call.name === "weather" && output?.source)
        source(output.source, "Open-Meteo · " + output.date);
      if (e.call.name === "search")
        for (const hit of output?.hits || []) source(hit.source, hit.title);
    }
    feed.append(detail);
  }
  if (errors[turn.status])
    feed.append(node("p", "pending", errors[turn.status]));
  feed.append(reply(turn.answer));
  if (sources.children.length) feed.append(sources);
  const copy = node("button", "icon copy");
  copy.title = "复制回答";
  copy.append(icon("copy", 16));
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(turn.answer);
      notice("已复制");
    } catch {
      notice("请手动选择文字复制");
    }
  };
  feed.append(copy);
}
function render(data) {
  current = data;
  const busy = pending.has(sid);
  $("stage").classList.toggle("empty", !data?.turns.length && !busy);
  $("title").textContent = data?.title || "Mini-Agent";
  $("title").classList.toggle("fresh", !data);
  $("rename").hidden = !data || busy;
  $("send").disabled = busy;
  input.placeholder = busy
    ? "正在处理，可以先写下一条问题…"
    : data
      ? "继续追问…"
      : "输入问题，或选择下方工具开始…";
  feed.replaceChildren();
  for (const turn of data?.turns || []) renderTurn(turn);
  if (busy) {
    addChat(pending.get(sid));
    feed.append(node("div", "pending", "正在处理，请稍候…"));
  }
  showTodos(data?.todos || []);
  feed.scrollTop = feed.scrollHeight;
  resize();
}
async function route() {
  if (sid) drafts.set(sid, input.value);
  const hash = location.hash.slice(1);
  sid = /^[a-f0-9]{32}$/.test(hash)
    ? hash
    : crypto.randomUUID().replaceAll("-", "");
  const id = sid;
  input.value = drafts.get(id) || "";
  showError();
  render(null);
  renderList();
  if (id === hash) {
    try {
      const detail = await api("view");
      if (id === sid) render(detail);
    } catch (e) {
      if (id === sid && !pending.has(id)) showError(e.message);
    }
  }
}
window.onhashchange = route;
$("new").onclick = () => {
  toggleDrawer(false);
  $("filter").value = "";
  if (location.hash) location.hash = "";
  else route();
  input.focus();
};
input.oninput = resize;
input.onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    if (!$("send").disabled) $("composer").requestSubmit();
  }
};
document.onkeydown = (e) => {
  if (e.key === "Escape") {
    toggleTools(false);
    toggleDrawer(false);
  }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    $("new").click();
  }
};
$("composer").onsubmit = async (e) => {
  e.preventDefault();
  const text = input.value.trim(),
    id = sid;
  if (!text) {
    input.focus();
    return;
  }
  if (pending.has(id)) return;
  if (location.hash !== "#" + id) history.replaceState(null, "", "#" + id);
  input.value = "";
  drafts.delete(id);
  showError();
  pending.set(id, text);
  render(current);
  try {
    const result = await api("send", { text });
    pending.delete(id);
    if (id === sid) render(result);
    await refresh().catch(() => notice("对话已保存，历史列表刷新失败"));
  } catch (err) {
    pending.delete(id);
    if (id === sid) {
      if (!input.value) input.value = text;
      render(current);
      showError(err.message + "。如有写入，请先刷新核对结果。");
    } else notice(err.message);
  }
};
$("rename").onclick = () => {
  $("name").value = current.title;
  $("dialog").showModal();
  $("name").select();
};
$("cancel").onclick = () => $("dialog").close();
$("edit").onsubmit = async (e) => {
  e.preventDefault();
  const id = sid;
  try {
    const data = await api("rename", { text: $("name").value });
    if (id === sid) render(data);
    await refresh();
  } catch (err) {
    notice(err.message);
  }
  $("dialog").close();
};
window.addEventListener("focus", () => refresh().catch(() => {}));
route()
  .then(refresh)
  .catch(() => showError("无法连接本地服务，请检查启动状态。"));

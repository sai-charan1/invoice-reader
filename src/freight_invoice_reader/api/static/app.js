// Freight invoice reader. No build step. Text from documents is untrusted, so it is only ever set with textContent.

const FIELD_LABELS = [
  ["invoice_number", "Invoice number"], ["invoice_date", "Invoice date"], ["due_date", "Due date"],
  ["terms", "Terms"], ["vendor", "Vendor"], ["bill_to", "Bill to"], ["pro_number", "PRO number"],
  ["bol_number", "BOL number"], ["load_number", "Load or ref"], ["po_number", "PO number"],
  ["origin", "Origin"], ["destination", "Destination"], ["carrier_mc", "MC number"], ["carrier_dot", "DOT number"],
  ["total", "Total"],
];
const LABEL = Object.fromEntries(FIELD_LABELS);
const EXPECTED = {
  invoice: ["invoice_number", "invoice_date", "total"],
  "rate confirmation": ["load_number", "total"],
};

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("data-") || k.startsWith("aria-") || k === "role" || k === "type" || k === "tabindex") node.setAttribute(k, v);
    else node[k] = v;
  }
  node.append(...kids);
  return node;
};
const money = (n) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

const state = { docs: [], errors: [], current: -1, busy: false, fed: new Set(), pinned: null };
const sources = new Map(); // "page:line" -> [ledger rows]

// ------------------------------------------------------------- talking to the API
async function postFiles(files) {
  if (!files.length || state.busy) return;
  state.busy = true;
  say(`Reading ${files.length} ${files.length === 1 ? "file" : "files"}`);
  renderPaper();
  const body = new FormData();
  for (const f of files) body.append("files", f, f.name);
  try {
    const res = await fetch("/api/v1/extract", { method: "POST", body });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "The files could not be read.");
    addResult(data);
  } catch (e) {
    state.errors.push({ filename: "Upload", detail: e.message });
    say(e.message);
  } finally {
    state.busy = false;
    render();
  }
}

async function loadSample() {
  if (state.busy) return;
  state.busy = true;
  renderPaper();
  try {
    const res = await fetch("/api/v1/sample");
    addResult(await res.json());
  } catch {
    state.errors.push({ filename: "Sample", detail: "The sample invoice could not be loaded." });
  } finally {
    state.busy = false;
    render();
  }
}

function addResult(data) {
  const first = state.docs.length;
  state.docs.push(...data.documents);
  state.errors.push(...data.errors);
  if (data.documents.length) state.current = first;
  const flagged = data.documents.filter((d) => d.status === "review").length;
  say(`Read ${data.documents.length} ${data.documents.length === 1 ? "file" : "files"}` +
      (flagged ? `, ${flagged} need review.` : ".") + (data.errors.length ? ` ${data.errors.length} could not be read.` : ""));
}

async function download() {
  if (!state.docs.length) return;
  const res = await fetch("/api/v1/export", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ documents: state.docs }),
  });
  if (!res.ok) { say("The spreadsheet could not be made."); return; }
  const url = URL.createObjectURL(await res.blob());
  const a = el("a", { href: url, download: "invoices.xlsx" });
  document.body.append(a); a.click(); a.remove();
  URL.revokeObjectURL(url);
  say("Spreadsheet downloaded.");
}

function say(text) { $("live").textContent = text; }

// ------------------------------------------------------------------- rendering
function render() {
  $("download").disabled = state.docs.length === 0;
  $("desk").classList.toggle("is-empty", state.docs.length === 0);
  renderFiles();
  renderPaper();
  renderLedger();
}

function renderFiles() {
  const list = $("files");
  list.replaceChildren();
  state.docs.forEach((d, i) => {
    const btn = el("button", { class: "file", type: "button", "aria-current": String(i === state.current) },
      el("span", { class: "file-name", text: d.filename }),
      el("span", { class: "file-meta" },
        el("span", { text: d.kind === "invoice" ? "Invoice" : "Rate confirmation" }),
        stamp(d.status)));
    btn.addEventListener("click", () => { state.current = i; clearTrace(); render(); });
    list.append(el("li", {}, btn));
  });
  state.errors.forEach((e) => {
    list.append(el("li", {}, el("div", { class: "file file-error" },
      el("span", { class: "file-name", text: e.filename }),
      el("p", { class: "detail", text: e.detail }))));
  });
  $("files-nav").hidden = state.docs.length + state.errors.length === 0;
}

function stamp(status) {
  return el("span", { class: `stamp stamp-${status}`, text: status === "ok" ? "OK" : "Needs review" });
}

function renderPaper() {
  const sheet = $("sheet");
  sheet.replaceChildren();
  sources.clear();
  const doc = state.docs[state.current];

  if (state.busy) {
    sheet.append(typed([el("p", { class: "caret", text: "Reading" })]));
    return;
  }
  if (!doc) {
    sheet.append(typed([
      el("p", { text: "Drop carrier invoices or rate confirmations here." }),
      el("p", { class: "hint", text: "PDF, PNG, JPG or TIFF. Scans are read with OCR." }),
      el("p", { class: "hint", text: "Files are read in memory and discarded. Nothing is stored." }),
      el("div", { class: "actions" },
        el("button", { class: "btn btn-primary", type: "button", id: "choose", text: "Choose files" }),
        el("button", { class: "btn", type: "button", id: "sample", text: "Read a sample invoice" })),
    ]));
    $("choose").addEventListener("click", () => $("picker").click());
    $("sample").addEventListener("click", loadSample);
    return;
  }

  const sourceKeys = new Set();
  for (const f of Object.values(doc.fields)) sourceKeys.add(`${f.page}:${f.line}`);
  for (const it of doc.items) sourceKeys.add(`${it.page}:${it.line}`);

  const animate = !reduceMotion && !state.fed.has(doc.filename + state.current);
  state.fed.add(doc.filename + state.current);

  let lastPage = 0, index = 0;
  for (const line of doc.lines) {
    if (line.page !== lastPage) {
      if (lastPage) sheet.append(el("div", { class: "page-break", text: `Page ${line.page}` }));
      lastPage = line.page;
    }
    const key = `${line.page}:${line.n}`;
    const node = el("div", { class: "line", "data-key": key },
      el("span", { class: "no", text: String(line.n) }),
      el("span", { class: "text", text: line.text }));
    if (Math.floor(index / 3) % 2 === 0) node.dataset.band = "1";
    if (sourceKeys.has(key)) node.classList.add("is-source");
    if (animate && index < 40) { node.classList.add("feed-in"); node.style.setProperty("--i", String(index)); }
    sheet.append(node);
    index += 1;
  }
}

function typed(children) { return el("div", { class: "typed" }, ...children); }

function renderLedger() {
  const root = $("ledger");
  root.replaceChildren();
  const doc = state.docs[state.current];
  if (!doc) { root.hidden = true; return; }
  root.hidden = false;

  root.append(el("h2", { text: doc.filename }),
    el("p", { class: "kind", text: `${doc.kind === "invoice" ? "Invoice" : "Rate confirmation"}, read ${doc.method === "ocr" ? "from a scan" : "from the text in the PDF"}` }));

  const verdict = el("div", { class: "verdict" }, stamp(doc.status));
  if (doc.warnings.length) {
    verdict.append(el("ul", {}, ...doc.warnings.map((w) => el("li", { text: w }))));
  } else {
    verdict.append(el("p", { text: doc.total != null && doc.items.length ? "Charge lines match the total." : "Nothing needs checking." }));
  }
  root.append(verdict);

  // Fields
  root.append(el("h3", { class: "group", text: "Fields" }));
  const rows = el("div", { class: "rows" });
  for (const [key] of FIELD_LABELS) {
    const f = doc.fields[key];
    if (f) rows.append(row(LABEL[key], f.value, f.page, f.line));
    else if ((EXPECTED[doc.kind] || []).includes(key)) rows.append(missing(LABEL[key]));
  }
  root.append(rows);

  // Charges
  if (doc.items.length) {
    root.append(el("h3", { class: "group", text: "Charges" }));
    const charges = el("div", { class: "rows" });
    for (const it of doc.items) charges.append(row(it.description, money(it.amount), it.page, it.line, "charge"));
    root.append(charges);
    const sums = el("div", { class: "sums" },
      el("div", {}, el("span", { text: "Charges add up to" }), el("span", { text: money(doc.items_sum) })));
    if (doc.total != null) {
      const diff = Math.round((doc.items_sum - doc.total) * 100) / 100;
      sums.append(el("div", { class: "rule" }),
        el("div", {}, el("span", { text: "Total on the document" }), el("span", { text: money(doc.total) })),
        el("div", { class: "diff", "data-bad": String(diff !== 0), text: diff === 0 ? "They match." : `They differ by ${money(Math.abs(diff))}.` }));
    }
    root.append(sums);
  }
  for (const n of doc.notes) root.append(el("p", { class: "note", text: n }));
  root.append(el("p", { class: "privacy", text: "Hover or focus a value to see the line it came from." }));
}

function row(label, value, page, line, extra = "") {
  const key = `${page}:${line}`;
  const node = el("button", { class: `row ${extra}`.trim(), type: "button", "data-key": key },
    el("span", { class: "label", text: label }),
    el("span", { class: "value", text: value }));
  const on = () => trace(node, key);
  node.addEventListener("mouseenter", on);
  node.addEventListener("focus", on);
  node.addEventListener("mouseleave", () => { if (document.activeElement !== node) clearTrace(); });
  node.addEventListener("blur", clearTrace);
  node.addEventListener("click", () => { state.pinned = key; on(); });
  return node;
}

function missing(label) {
  return el("div", { class: "row row-missing" },
    el("span", { class: "label", text: label }),
    el("span", { class: "value", text: "Not found on the page" }));
}

// ---------------------------------------------------------------- the trace
function lineEl(key) { return document.querySelector(`.line[data-key="${key}"]`); }

function trace(rowEl, key) {
  clearTrace();
  const line = lineEl(key);
  if (!line) return;
  line.classList.add("is-lit");
  rowEl.dataset.lit = "true";
  line.scrollIntoView({ block: "nearest", behavior: reduceMotion ? "auto" : "smooth" });
  requestAnimationFrame(() => draw(rowEl, line));
}

function draw(rowEl, line) {
  const svg = $("trace");
  svg.replaceChildren();
  if (getComputedStyle(svg).display === "none") return;
  const a = rowEl.getBoundingClientRect(), b = line.getBoundingClientRect();
  const sheet = $("sheet").getBoundingClientRect();
  const y1 = a.top + a.height / 2;
  const y2 = Math.min(Math.max(b.top + b.height / 2, sheet.top + 4), sheet.bottom - 4);
  const x1 = a.left, x2 = $("paper").getBoundingClientRect().right - 6;
  const mid = x2 + (x1 - x2) / 2;
  const NS = "http://www.w3.org/2000/svg";
  const path = document.createElementNS(NS, "path");
  path.setAttribute("d", `M${x1},${y1} H${mid} V${y2} H${x2}`);
  svg.append(path);
  for (const [x, y] of [[x1, y1], [x2, y2]]) {
    const c = document.createElementNS(NS, "circle");
    c.setAttribute("cx", String(x)); c.setAttribute("cy", String(y)); c.setAttribute("r", "5");
    svg.append(c);
  }
}

function clearTrace() {
  document.querySelectorAll(".is-lit").forEach((n) => n.classList.remove("is-lit"));
  document.querySelectorAll("[data-lit]").forEach((n) => n.removeAttribute("data-lit"));
  $("trace").replaceChildren();
}

for (const target of [window, $("sheet"), $("ledger")]) {
  target.addEventListener("scroll", () => {
    const active = document.querySelector(".row[data-lit]");
    if (active) draw(active, document.querySelector(".is-lit"));
  }, { passive: true });
}
window.addEventListener("resize", () => {
  const active = document.querySelector(".row[data-lit]");
  const lit = document.querySelector(".line.is-lit");
  if (active && lit) draw(active, lit);
});

// Clicking a source line on the paper lights the value it produced.
$("sheet").addEventListener("click", (e) => {
  const line = e.target.closest(".line.is-source");
  if (!line) return;
  const match = [...document.querySelectorAll(".row[data-key]")].find((r) => r.dataset.key === line.dataset.key);
  if (match) { match.focus(); }
});

// ------------------------------------------------------------ files in, files out
$("add").addEventListener("click", () => $("picker").click());
$("picker").addEventListener("change", (e) => { postFiles([...e.target.files]); e.target.value = ""; });
$("download").addEventListener("click", download);

let depth = 0;
window.addEventListener("dragenter", (e) => { e.preventDefault(); depth += 1; $("veil").hidden = false; });
window.addEventListener("dragleave", () => { depth = Math.max(0, depth - 1); if (!depth) $("veil").hidden = true; });
window.addEventListener("dragover", (e) => e.preventDefault());
window.addEventListener("drop", (e) => {
  e.preventDefault(); depth = 0; $("veil").hidden = true;
  postFiles([...(e.dataTransfer?.files || [])]);
});

// OCR availability, so a scan never fails with no warning.
fetch("/api/v1/health").then((r) => r.json()).then((h) => {
  const o = $("ocr");
  o.hidden = false;
  o.dataset.ok = String(h.ocr_available);
  o.textContent = h.ocr_available ? "Scans can be read" : "Scans cannot be read on this server";
}).catch(() => {});

render();

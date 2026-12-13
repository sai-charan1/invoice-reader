// Freight invoice reader. No build step. Text from documents is untrusted, so it is only ever set with textContent.

const FIELD_LABELS = [
  ["invoice_number", "Invoice number"], ["invoice_date", "Invoice date"], ["due_date", "Due date"],
  ["terms", "Terms"], ["vendor", "Vendor"], ["bill_to", "Bill to"], ["pro_number", "PRO number"],
  ["bol_number", "BOL number"], ["load_number", "Load or ref"], ["po_number", "PO number"],
  ["origin", "Origin"], ["destination", "Destination"], ["carrier_mc", "MC number"], ["carrier_dot", "DOT number"],
  ["total", "Total"],
];
const LABEL = Object.fromEntries(FIELD_LABELS);
const EXPECTED = { invoice: ["invoice_number", "invoice_date", "total"], "rate confirmation": ["load_number", "total"] };
const REFERENCE_KEYS = ["load_number", "pro_number", "bol_number", "po_number"];
const MAX_DOCS = 200;
const KIND = { invoice: "Invoice", "rate confirmation": "Rate confirmation" };

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("data-") || k.startsWith("aria-") || ["role", "type", "for", "tabindex"].includes(k)) node.setAttribute(k, v === true ? "" : v);
    else node[k] = v;
  }
  node.append(...kids.filter((k) => k !== null && k !== undefined && k !== false));
  return node;
};
const money = (n) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const usd = (n) => `${n < 0 ? "-" : ""}$${money(Math.abs(n))}`;
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const limits = { maxFiles: 25 };
const state = {
  docs: [], reviews: [], errors: [], current: 0, filter: "all", busy: 0,
  editing: null, // { kind: "field" | "item", key }
  fed: new WeakSet(), token: 0, removed: null,
};

// ------------------------------------------------------------- talking to the API
const post = (url, body) => fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

function busy(on) {
  state.busy += on ? 1 : -1;
  $("progress").hidden = state.busy === 0;
  document.body.setAttribute("aria-busy", String(state.busy > 0));
}

async function addFiles(files) {
  if (!files.length) return;
  if (state.docs.length + files.length > MAX_DOCS) { toast(`Up to ${MAX_DOCS} files can be open at once.`); return; }
  busy(true);
  say(`Reading ${plural(files.length, "file")}`);
  renderPaper();
  const first = state.docs.length;
  let readCount = 0, failed = 0;
  try {
    // The server takes a limited number of files per request, so a bigger drop is sent in batches.
    for (let at = 0; at < files.length; at += limits.maxFiles) {
      const body = new FormData();
      for (const f of files.slice(at, at + limits.maxFiles)) body.append("files", f, f.name);
      const res = await fetch("/api/v1/extract", { method: "POST", body });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "The files could not be read.");
      state.docs.push(...data.documents);
      state.errors.push(...data.errors);
      readCount += data.documents.length;
      failed += data.errors.length;
    }
  } catch (e) {
    state.errors.push({ filename: "Upload", detail: e.message });
    failed += 1;
  }
  try {
    if (readCount) { state.current = first; state.filter = "all"; }
    await refresh();
    const flagged = state.reviews.slice(first).filter((r) => r.status === "review").length;
    say(`Read ${plural(readCount, "file")}` + (flagged ? `, ${flagged} need review.` : ".") + (failed ? ` ${plural(failed, "file")} could not be read.` : ""));
  } finally {
    busy(false);
    render();
  }
}

async function loadSample() {
  busy(true);
  try {
    const res = await fetch("/api/v1/sample");
    const data = await res.json();
    state.docs.push(...data.documents);
    state.current = state.docs.length - 1;
    await refresh();
  } catch {
    state.errors.push({ filename: "Sample", detail: "The sample invoice could not be loaded." });
    render();
  } finally { busy(false); }
}

// Send every document back to be re-checked: after an edit, a removal, or new files.
async function refresh() {
  const mine = ++state.token;
  if (!state.docs.length) { state.reviews = []; render(); return; }
  const res = await post("/api/v1/review", { documents: state.docs });
  if (mine !== state.token) return;
  if (!res.ok) { toast("The documents could not be re-checked."); render(); return; }
  const data = await res.json();
  state.docs = data.documents;
  state.reviews = data.reviews;
  state.current = Math.min(state.current, state.docs.length - 1);
  render();
}

async function download(format) {
  if (!state.docs.length) return;
  const res = await post(`/api/v1/export?format=${format}`, { documents: state.docs });
  if (!res.ok) { toast("The file could not be made."); return; }
  const url = URL.createObjectURL(await res.blob());
  const a = el("a", { href: url, download: format === "csv" ? "invoices.csv" : "invoices.xlsx" });
  document.body.append(a); a.click(); a.remove();
  URL.revokeObjectURL(url);
  say(format === "csv" ? "CSV downloaded." : "Spreadsheet downloaded.");
}

function say(text) { $("live").textContent = ""; setTimeout(() => { $("live").textContent = text; }, 30); }

let toastTimer = 0;
function toast(text, action) {
  $("toast-text").textContent = text;
  const btn = $("toast-action");
  btn.hidden = !action;
  btn.onclick = action ? () => { action.run(); hideToast(); } : null;
  if (action) btn.textContent = action.label;
  $("toast").hidden = false;
  say(text);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(hideToast, action ? 9000 : 4500);
}
function hideToast() { $("toast").hidden = true; }

// ------------------------------------------------------------------ derived values
const doc = () => state.docs[state.current];
const review = (i = state.current) => state.reviews[i];
const statusOf = (i) => (state.docs[i]?.checked ? "checked" : state.reviews[i]?.status ?? "ok");

function parseMoney(text) {
  const t = String(text).trim().replace(/\s/g, "");
  const m = /^(\(?)(-?)\$?(-?)([\d,]+(?:\.\d{1,2})?)\)?$/.exec(t);
  if (!m || !/\d/.test(m[4])) return null;
  const n = parseFloat(m[4].replace(/,/g, ""));
  if (!Number.isFinite(n)) return null;
  return m[1] || m[2] || m[3] ? -n : n;
}

function dueNote(value) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!m) return null;
  const due = new Date(+m[1], +m[2] - 1, +m[3]);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const days = Math.round((due - today) / 86400000);
  if (days === 0) return { text: "due today", late: false };
  if (days > 0) return { text: `due in ${plural(days, "day")}`, late: false };
  return { text: `${plural(-days, "day")} overdue`, late: true };
}

// ------------------------------------------------------------------- rendering
function render() {
  const has = state.docs.length > 0;
  $("download").disabled = !has;
  $("csv").disabled = !has;
  $("desk").classList.toggle("is-empty", !has);
  $("hint").hidden = !has;
  const flagged = state.docs.filter((_, i) => statusOf(i) === "review").length;
  document.title = (flagged ? `(${flagged}) ` : "") + "Freight invoice reader";
  renderTape();
  renderFiles();
  renderPaper();
  renderLedger();
}

function renderTape() {
  const tape = $("tape");
  tape.replaceChildren();
  tape.hidden = !state.docs.length;
  if (!state.docs.length) return;
  const invoices = state.docs.filter((d) => d.kind === "invoice");
  const billed = invoices.reduce((s, d) => s + (d.total ?? 0), 0);
  const over = state.reviews.reduce((s, r) => s + (r.state === "over" ? r.difference : 0), 0);
  const flagged = state.docs.filter((_, i) => statusOf(i) === "review").length;
  const dupes = state.reviews.filter((r) => r.duplicates.length).length;
  const unmatched = state.reviews.filter((r) => r.state === "no_rate_confirmation").length;
  const figs = [
    [String(state.docs.length), state.docs.length === 1 ? "file" : "files", ""],
    [String(flagged), "need review", flagged ? "warn" : "good"],
    [usd(billed), `billed on ${plural(invoices.length, "invoice")}`, ""],
  ];
  if (over > 0) figs.push([usd(over), "over the rate confirmation", "warn"]);
  if (dupes) figs.push([String(dupes), dupes === 1 ? "possible duplicate" : "possible duplicates", "warn"]);
  if (unmatched) figs.push([String(unmatched), unmatched === 1 ? "invoice with no rate confirmation" : "invoices with no rate confirmation", ""]);
  for (const [n, label, cls] of figs) tape.append(el("div", { class: `fig ${cls}`.trim() }, el("b", { text: n }), el("span", { text: label })));
}

// An invoice with no reference number at all cannot be matched, so offer the one that would let it be.
const hasReference = (d) => REFERENCE_KEYS.some((k) => d.fields[k]);
const expectedKeys = (d) => [...(EXPECTED[d.kind] || []), ...(d.kind === "invoice" && !hasReference(d) ? ["load_number"] : [])];

function stamp(status) {
  const text = { ok: "OK", review: "Needs review", checked: "Checked" }[status];
  return el("span", { class: `stamp stamp-${status}`, text });
}

function visible(i) {
  const s = statusOf(i);
  return state.filter === "all" || (state.filter === "review" && s === "review") || (state.filter === "ok" && s !== "review");
}

function renderFiles() {
  const nav = $("files-nav");
  const list = $("files");
  const filters = $("filters");
  list.replaceChildren(); filters.replaceChildren();
  nav.hidden = state.docs.length + state.errors.length === 0;
  const counts = { all: state.docs.length, review: 0, ok: 0 };
  state.docs.forEach((_, i) => { counts[statusOf(i) === "review" ? "review" : "ok"] += 1; });
  if (state.docs.length > 1) {
    for (const [key, label] of [["all", "All"], ["review", "Needs review"], ["ok", "OK"]]) {
      const b = el("button", { class: "chip", type: "button", "aria-pressed": String(state.filter === key), text: `${label} ${counts[key]}` });
      b.addEventListener("click", () => {
        state.filter = key;
        const first = state.docs.findIndex((_, i) => visible(i));
        if (first >= 0 && !visible(state.current)) state.current = first;
        render();
      });
      filters.append(b);
    }
  }
  let shown = 0;
  state.docs.forEach((d, i) => {
    if (!visible(i)) return;
    shown += 1;
    const btn = el("button", { class: "file", type: "button", "aria-current": String(i === state.current) },
      el("span", { class: "file-name", text: d.filename }),
      el("span", { class: "file-meta" }, el("span", { text: KIND[d.kind] }), stamp(statusOf(i))),
      d.total != null ? el("span", { class: "file-meta" }, el("span", { class: "file-sum", text: usd(d.total) })) : null);
    btn.addEventListener("click", () => { state.current = i; state.editing = null; clearTrace(); render(); });
    const rm = el("button", { class: "remove", type: "button", "aria-label": `Remove ${d.filename}`, text: "×" });
    rm.addEventListener("click", () => removeDoc(i));
    list.append(el("li", {}, btn, rm));
  });
  if (!shown && state.docs.length) list.append(el("li", { class: "empty-filter", text: "Nothing here." }));
  state.errors.forEach((e, i) => {
    const detail = e.detail.startsWith(e.filename) ? e.detail.slice(e.filename.length).trim() : e.detail;
    const rm = el("button", { class: "remove", type: "button", "aria-label": `Dismiss message for ${e.filename}`, text: "×" });
    rm.addEventListener("click", () => { state.errors.splice(i, 1); renderFiles(); });
    list.append(el("li", {}, el("div", { class: "file file-error", role: "group", "aria-label": `Could not read ${e.filename}` },
      el("span", { class: "file-name", text: e.filename }),
      el("p", { class: "detail", text: detail.charAt(0).toUpperCase() + detail.slice(1) })), rm));
  });
}

function removeDoc(i) {
  const [gone] = state.docs.splice(i, 1);
  state.removed = { gone, at: i };
  if (state.current >= state.docs.length) state.current = Math.max(0, state.docs.length - 1);
  state.editing = null;
  clearTrace();
  refresh();
  toast(`Removed ${gone.filename}.`, {
    label: "Undo",
    run: () => { state.docs.splice(state.removed.at, 0, state.removed.gone); state.current = state.removed.at; refresh(); },
  });
}

function typed(children) { return el("div", { class: "typed" }, ...children); }

function renderPaper() {
  const sheet = $("sheet");
  sheet.replaceChildren();
  const d = doc();
  if (!d) {
    if (state.busy) { sheet.append(typed([el("p", { class: "caret", text: "Reading" })])); return; }
    sheet.append(typed([
      el("p", { text: "Drop carrier invoices and rate confirmations here." }),
      el("p", { class: "hint-line", text: "Add the rate confirmation for a load and each invoice for it is checked against what was agreed." }),
      el("p", { class: "hint-line", text: "PDF, PNG, JPG or TIFF. Scans are read with OCR." }),
      el("p", { class: "hint-line", text: "Files are read in memory and discarded. Nothing is stored." }),
      el("div", { class: "actions" },
        el("button", { class: "btn btn-primary", type: "button", id: "choose", text: "Choose files" }),
        el("button", { class: "btn", type: "button", id: "sample", text: "Read a sample invoice" })),
    ]));
    $("choose").addEventListener("click", () => $("picker").click());
    $("sample").addEventListener("click", loadSample);
    return;
  }
  const keys = new Set();
  for (const f of Object.values(d.fields)) if (f.line) keys.add(`${f.page}:${f.line}`);
  for (const it of d.items) keys.add(`${it.page}:${it.line}`);
  const animate = !reduceMotion && !state.fed.has(d);
  state.fed.add(d);
  let lastPage = 0, index = 0;
  for (const line of d.lines) {
    if (line.page !== lastPage) {
      if (lastPage) sheet.append(el("div", { class: "page-break", text: `Page ${line.page}` }));
      lastPage = line.page;
    }
    const key = `${line.page}:${line.n}`;
    const node = el("div", { class: "line", "data-key": key },
      el("span", { class: "no", text: String(line.n) }),
      el("span", { class: "text", text: line.text }));
    if (Math.floor(index / 3) % 2 === 0) node.dataset.band = "1";
    if (keys.has(key)) node.classList.add("is-source");
    if (animate && index < 40) { node.classList.add("feed-in"); node.style.setProperty("--i", String(index)); }
    sheet.append(node);
    index += 1;
  }
}

function renderLedger() {
  const root = $("ledger");
  root.replaceChildren();
  const d = doc(), r = review();
  if (!d || !r) { root.hidden = true; return; }
  root.hidden = false;

  root.append(el("h2", { text: d.filename }),
    el("p", { class: "kind", text: `${KIND[d.kind]}, read ${d.method === "ocr" ? "from a scan" : "from the text in the PDF"}` }));

  const status = statusOf(state.current);
  // The match panel below already says how far over or under an invoice is, so that is not repeated here.
  const reasons = [...d.warnings, ...r.problems.filter((t) => !(["over", "under"].includes(r.state) && t.startsWith("Billed ")))];
  const top = el("div", { class: "verdict-row" }, stamp(status));
  const toggle = el("button", { class: "mini", type: "button", "aria-pressed": String(d.checked), text: d.checked ? "Checked by you" : "Mark as checked" });
  toggle.addEventListener("click", () => { const now = !d.checked; d.checked = now; refresh().then(() => say(now ? "Marked as checked." : "Check removed.")); });
  if (reasons.length || d.checked) top.append(toggle);
  root.append(top);
  if (reasons.length) root.append(el("ul", { class: "checks" }, ...reasons.map((t) => el("li", { text: t }))));
  else if (status !== "review") root.append(el("p", { class: "ok-line", text: d.total != null && d.items.length ? "Read cleanly, and the charge lines match the total." : "Nothing needs checking." }));

  root.append(matchPanel(d, r));

  root.append(el("h3", { class: "group", text: "Fields" }));
  const rows = el("div", { class: "rows" });
  for (const [key] of FIELD_LABELS) {
    const f = d.fields[key];
    if (f) rows.append(fieldRow(key, f));
    else if (expectedKeys(d).includes(key)) rows.append(missingRow(key));
  }
  root.append(rows);

  if (d.items.length) {
    root.append(el("h3", { class: "group", text: "Charges" }));
    const charges = el("div", { class: "rows" });
    d.items.forEach((it, i) => charges.append(itemRow(it, i)));
    root.append(charges);
    const sums = el("div", { class: "sums" },
      el("div", {}, el("span", { text: "Charges add up to" }), el("span", { text: money(d.items_sum) })));
    if (d.total != null) {
      const diff = Math.round((d.items_sum - d.total) * 100) / 100;
      sums.append(el("div", { class: "rule" }),
        el("div", {}, el("span", { text: "Total on the document" }), el("span", { text: money(d.total) })),
        el("div", { class: "diff", "data-bad": String(diff !== 0), text: diff === 0 ? "They match." : `They differ by ${money(Math.abs(diff))}.` }));
    }
    root.append(sums);
  }
  for (const n of d.notes) root.append(el("p", { class: "note", text: n }));
  root.append(el("p", { class: "privacy", text: "Hover or focus a value to see the line it came from." }));
}

// ---- the rate confirmation match
function jump(i) {
  state.current = i; state.editing = null; clearTrace();
  if (!visible(i)) state.filter = "all";
  render();
}

function docLink(i) {
  const b = el("button", { class: "link", type: "button", text: state.docs[i].filename });
  b.addEventListener("click", () => jump(i));
  return b;
}

function matchPanel(d, r) {
  if (d.kind === "rate confirmation") {
    const p = el("div", { class: "panel" }, el("h3", { text: "Rate confirmation" }));
    p.append(el("p", {}, "Agreed rate ", el("span", { class: "amt", text: r.agreed != null ? usd(r.agreed) : "not found" }), "."));
    if (r.matched_with.length) {
      p.append(el("p", { text: `Invoiced on ${plural(r.matched_with.length, "invoice")}:` }),
        el("ul", {}, ...r.matched_with.map((i) => el("li", {}, docLink(i), state.docs[i].total != null ? ` ${usd(state.docs[i].total)}` : ""))));
    } else p.append(el("p", { text: "No invoice for this load yet. Add the carrier invoice to check it." }));
    return p;
  }
  if (r.state === "no_rate_confirmation") {
    const noRef = !hasReference(d);
    const why = r.matched_with.length
      ? "The rate confirmations found for this load do not agree, so nothing can be compared."
      : noRef
        ? "No load, PRO, BOL or PO number was read from this invoice, so it cannot be matched. Enter the load number to check it."
        : "No rate confirmation for this load is open. Add it to check what was billed against what was agreed.";
    const p = el("div", { class: "panel" }, el("h3", { text: "Not checked against a rate confirmation" }), el("p", { text: why }));
    const act = el("button", { class: "mini", type: "button", text: noRef ? "Enter the load number" : "Add a rate confirmation" });
    act.addEventListener("click", () => (noRef ? startEdit({ kind: "field", key: "load_number" }) : $("picker").click()));
    p.append(el("div", { class: "actions" }, act));
    return p;
  }
  const rc = r.matched_with[0];
  const head = el("p", {}, "Rate confirmation: ", docLink(rc), r.reference ? ` (${r.reference})` : "");
  if (r.state === "matched") {
    return el("div", { class: "panel good" }, el("h3", { text: "Matches the rate confirmation" }), head,
      el("p", {}, "Billed ", el("span", { class: "amt", text: usd(r.billed) }), ", agreed ", el("span", { class: "amt", text: usd(r.agreed) }), "."));
  }
  const word = r.state === "over" ? "over" : "under";
  const p = el("div", { class: "panel bad" }, el("h3", { text: `${usd(Math.abs(r.difference))} ${word} the rate confirmation` }), head,
    el("p", {}, "Billed ", el("span", { class: "amt", text: usd(r.billed) }), ", agreed ", el("span", { class: "amt", text: usd(r.agreed) }), "."));
  if (r.extras.length) {
    p.append(el("p", { text: "Charges not on the rate confirmation:" }),
      el("ul", {}, ...r.extras.map((e) => el("li", {}, `${e.description} `, el("span", { class: "amt", text: usd(e.amount) })))));
    const gap = Math.round((r.difference - r.explained) * 100) / 100;
    p.append(el("p", { text: gap === 0 ? "Together they account for the whole difference." : gap > 0 ? `That leaves ${usd(gap)} unexplained.` : "Together they come to more than the difference." }));
  }
  if (r.state === "over") {
    const copy = el("button", { class: "mini", type: "button", text: "Copy a note to the carrier" });
    copy.addEventListener("click", () => copyText(disputeNote(d, r), "Note copied."));
    p.append(el("div", { class: "actions" }, copy));
  }
  return p;
}

function disputeNote(d, r) {
  const inv = d.fields.invoice_number?.value;
  const vendor = d.fields.vendor?.value;
  const lines = [
    `${vendor ? `${vendor}: ` : ""}invoice${inv ? ` ${inv}` : ""}${r.reference ? ` for load ${r.reference}` : ""}`,
    `Billed ${usd(r.billed)}. The rate confirmation says ${usd(r.agreed)}. That is ${usd(r.difference)} over.`,
  ];
  if (r.extras.length) lines.push(`Charges not on the rate confirmation: ${r.extras.map((e) => `${e.description} ${usd(e.amount)}`).join(", ")}.`);
  lines.push("Please send supporting documents for the extra charges, or a corrected invoice.");
  return lines.join("\n");
}

async function copyText(text, done) {
  try { await navigator.clipboard.writeText(text); toast(done); }
  catch {
    const ta = el("textarea", { value: text }); ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.append(ta); ta.select();
    try { document.execCommand("copy"); toast(done); } catch { toast("Copying is blocked in this browser."); }
    ta.remove();
  }
}

// ---- rows
function startEdit(spec) { state.editing = spec; renderLedger(); document.querySelector(".row.editing input")?.select(); }
function sameEdit(spec) { return state.editing && state.editing.kind === spec.kind && state.editing.key === spec.key; }

function fieldRow(key, f) {
  const spec = { kind: "field", key };
  if (sameEdit(spec)) return editForm(spec, LABEL[key], f.value, key === "total" ? "money" : "text");
  const sub = key === "due_date" ? dueNote(f.value) : null;
  const pick = el("button", { class: "pick", type: "button" },
    el("span", { class: "label", text: LABEL[key] }),
    el("span", { class: "value" }, f.value, f.edited ? el("span", { class: "edited", text: "edited" }) : null,
      sub ? el("span", { class: `sub ${sub.late ? "late" : ""}`.trim(), text: sub.text }) : null));
  const at = f.line ? `${f.page}:${f.line}` : null;
  const node = el("div", { class: "row", "data-key": at }, pick, editButton(LABEL[key], spec));
  wireTrace(node, pick, at);
  pick.addEventListener("keydown", (e) => { if (e.key === "F2") startEdit(spec); });
  return node;
}

function itemRow(it, i) {
  const spec = { kind: "item", key: i };
  if (sameEdit(spec)) return editForm(spec, it.description, money(it.amount), "money");
  const pick = el("button", { class: "pick", type: "button" },
    el("span", { class: "label", text: it.description }),
    el("span", { class: "value" }, money(it.amount), it.edited ? el("span", { class: "edited", text: "edited" }) : null));
  const at = `${it.page}:${it.line}`;
  const node = el("div", { class: "row charge", "data-key": at }, pick, editButton(it.description, spec));
  wireTrace(node, pick, at);
  return node;
}

function missingRow(key) {
  const spec = { kind: "field", key };
  if (sameEdit(spec)) return editForm(spec, LABEL[key], "", key === "total" ? "money" : "text");
  return el("div", { class: "row row-missing" },
    el("span", { class: "pick" }, el("span", { class: "label", text: LABEL[key] }), el("span", { class: "value", text: "Not found on the page" })),
    editButton(LABEL[key], spec, "Enter by hand"));
}

function editButton(label, spec, text = "Edit") {
  const b = el("button", { class: "edit", type: "button", "aria-label": `${text === "Edit" ? "Edit" : "Enter"} ${label}`, text });
  b.addEventListener("click", () => startEdit(spec));
  return b;
}

function editForm(spec, label, value, mode) {
  const id = `edit-${spec.kind}-${spec.key}`;
  const input = el("input", { id, type: "text", value, autocomplete: "off", spellcheck: false, "aria-describedby": `${id}-err` });
  const err = el("p", { class: "err", id: `${id}-err`, role: "alert" });
  const save = el("button", { class: "mini", type: "button", text: "Save" });
  const cancel = el("button", { class: "mini", type: "button", text: "Cancel" });
  const fail = (msg) => { err.textContent = msg; input.setAttribute("aria-invalid", "true"); input.focus(); };
  const commit = () => {
    const text = input.value.trim();
    if (!text) return fail("Enter a value, or cancel.");
    if (mode === "money" && parseMoney(text) === null) return fail("Enter an amount, like 1,450.00.");
    const d = doc();
    if (spec.kind === "item") {
      const it = d.items[spec.key];
      const n = parseMoney(text);
      if (n !== it.amount) { it.amount = n; it.edited = true; }
    } else {
      const f = d.fields[spec.key];
      if (f) { if (f.value !== text) { f.value = text; f.edited = true; } }
      else d.fields[spec.key] = { value: text, page: 0, line: 0, text: "Entered by hand", edited: true };
    }
    state.editing = null;
    refresh().then(() => say(`${label} saved.`));
  };
  const stop = () => { state.editing = null; renderLedger(); };
  save.addEventListener("click", commit);
  cancel.addEventListener("click", stop);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); commit(); }
    if (e.key === "Escape") { e.preventDefault(); stop(); }
  });
  queueMicrotask(() => input.focus());
  return el("div", { class: "row editing" }, el("label", { for: id, text: label }), input, err, el("div", { class: "actions" }, save, cancel));
}

// ---------------------------------------------------------------- the trace
function lineEl(key) { return document.querySelector(`.line[data-key="${key}"]`); }

function wireTrace(row, pick, key) {
  if (!key) return;
  const on = () => trace(row, key);
  row.addEventListener("mouseenter", on);
  pick.addEventListener("focus", on);
  row.addEventListener("mouseleave", () => { if (!row.contains(document.activeElement)) clearTrace(); });
  row.addEventListener("focusout", (e) => { if (!row.contains(e.relatedTarget)) clearTrace(); });
}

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

const redraw = () => {
  const active = document.querySelector(".row[data-lit]");
  const lit = document.querySelector(".line.is-lit");
  if (active && lit) draw(active, lit);
};
for (const t of [window, $("sheet"), $("ledger")]) t.addEventListener("scroll", redraw, { passive: true });
window.addEventListener("resize", redraw);

// Clicking a source line on the paper moves to the value it produced.
$("sheet").addEventListener("click", (e) => {
  const line = e.target.closest(".line.is-source");
  if (!line) return;
  const row = [...document.querySelectorAll("#ledger .row[data-key]")].find((r) => r.dataset.key === line.dataset.key);
  row?.querySelector(".pick")?.focus();
});

// ------------------------------------------------------------ files in, files out, keys
$("add").addEventListener("click", () => $("picker").click());
$("picker").addEventListener("change", (e) => { addFiles([...e.target.files]); e.target.value = ""; });
$("download").addEventListener("click", () => download("xlsx"));
$("csv").addEventListener("click", () => download("csv"));

let depth = 0;
window.addEventListener("dragenter", (e) => { e.preventDefault(); depth += 1; $("veil").hidden = false; });
window.addEventListener("dragleave", () => { depth = Math.max(0, depth - 1); if (!depth) $("veil").hidden = true; });
window.addEventListener("dragover", (e) => e.preventDefault());
window.addEventListener("drop", (e) => {
  e.preventDefault(); depth = 0; $("veil").hidden = true;
  addFiles([...(e.dataTransfer?.files || [])]);
});

window.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target.closest("input, textarea, select")) return;
  const move = e.key === "j" || e.key === "J" ? 1 : e.key === "k" || e.key === "K" ? -1 : 0;
  if (!move) return;
  const order = state.docs.map((_, i) => i).filter(visible);
  const next = order[order.indexOf(state.current) + move];
  if (next === undefined) return;
  e.preventDefault();
  jump(next);
});

fetch("/api/v1/health").then((r) => r.json()).then((h) => {
  if (h.max_files) limits.maxFiles = h.max_files;
  const o = $("ocr");
  o.hidden = false;
  o.dataset.ok = String(h.ocr_available);
  o.textContent = h.ocr_available ? "Scans can be read" : "Scans cannot be read on this server";
}).catch(() => {});

render();

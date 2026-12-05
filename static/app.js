// Nyaya Saathi front end: plain JavaScript, no build step.

const $ = (id) => document.getElementById(id);
const state = { tab: "upload", sampleId: "", file: null, sessionId: null, history: [] };

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else node.setAttribute(k, v);
  }
  for (const c of children) node.append(c instanceof Node ? c : document.createTextNode(c ?? ""));
  return node;
}

function fill(listId, items, render) {
  const list = $(listId);
  list.replaceChildren(...items.map(render));
  return items.length;
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Something went wrong (${res.status}).`);
  return data;
}

function showError(message) {
  $("error").textContent = message;
  $("error").classList.toggle("hidden", !message);
}

// ---- setup -------------------------------------------------------------

async function init() {
  const cfg = await api("/api/config");
  $("model-name").textContent = cfg.model;
  if (cfg.demo_mode) $("mode-badge").classList.remove("hidden");
  $("lang").replaceChildren(...cfg.languages.map((l) => el("option", { value: l.code }, l.name)));
  $("samples").replaceChildren(
    ...cfg.samples.map((s) => {
      const b = el("button", { class: "sample", type: "button" }, el("strong", {}, s.title), el("small", {}, "Fictional sample document"));
      b.addEventListener("click", () => {
        state.sampleId = s.id;
        document.querySelectorAll(".sample").forEach((x) => x.classList.toggle("active", x === b));
      });
      return b;
    })
  );
  if (cfg.demo_mode) switchTab("sample");
}

function switchTab(tab) {
  state.tab = tab;
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === tab));
  for (const name of ["upload", "paste", "sample"]) $(`tab-${name}`).classList.toggle("hidden", name !== tab);
}

document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => switchTab(t.dataset.tab)));

function setFile(file) {
  state.file = file;
  $("file-name").textContent = file ? `Selected: ${file.name}` : "";
}
$("file").addEventListener("change", (e) => setFile(e.target.files[0] || null));
const drop = $("drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => setFile(e.dataTransfer.files[0] || null));

// ---- analyse -----------------------------------------------------------

$("analyze").addEventListener("click", async () => {
  showError("");
  const form = new FormData();
  form.append("lang", $("lang").value);
  if (state.tab === "upload") {
    if (!state.file) return showError("Choose a file first.");
    form.append("file", state.file);
  } else if (state.tab === "paste") {
    if (!$("text").value.trim()) return showError("Paste the document text first.");
    form.append("text", $("text").value);
  } else {
    if (!state.sampleId) return showError("Pick one of the samples first.");
    form.append("sample_id", state.sampleId);
  }

  $("analyze").disabled = true;
  $("loading").classList.remove("hidden");
  $("results").classList.add("hidden");
  try {
    const data = await api("/api/analyze", { method: "POST", body: form });
    state.sessionId = data.session_id;
    state.history = [];
    render(data.analysis, data.quote_checks);
  } catch (err) {
    showError(err.message);
  } finally {
    $("analyze").disabled = false;
    $("loading").classList.add("hidden");
  }
});

const URGENCY = {
  act_today: "⚠️ Act today",
  act_this_week: "📅 Act this week",
  no_rush: "✅ No rush",
};

function render(a, checks) {
  const urg = $("urgency");
  urg.className = `urgency ${a.urgency}`;
  urg.replaceChildren(el("strong", {}, URGENCY[a.urgency]), a.urgency_reason);

  $("doc-type").textContent = a.document_type;
  $("one-line").textContent = a.one_line;
  $("summary").textContent = a.plain_summary;

  fill("parties", a.parties, (p) => el("li", {}, el("strong", {}, p.name), ` · ${p.role}`));
  fill("money", a.money, (m) => el("li", {}, el("strong", {}, m.amount), ` · ${m.what_for}`));
  fill("dates", a.key_dates, (d) => {
    const li = el("li", { class: d.is_deadline ? "deadline" : "" }, el("span", { class: "when" }, d.date));
    if (d.is_deadline) li.append(el("span", { class: "tag" }, "Deadline"));
    li.append(el("div", {}, d.what_happens));
    return li;
  });
  fill("wants", a.what_they_want, (w) => el("li", {}, w));

  $("flag-count").textContent = a.risk_flags.length;
  fill("flags", a.risk_flags, (f, i) => {
    const check = checks[i];
    const badge =
      check === true ? el("span", { class: "check ok", title: "These exact words were found in your document" }, "✓ Quote found in document")
      : check === false ? el("span", { class: "check bad", title: "Could not find these exact words. Check the original." }, "⚠ Check this quote")
      : el("span", { class: "check na" }, "Quote from scanned document");
    return el("div", { class: `flag ${f.severity}` },
      el("div", { class: "flag-title" }, el("span", { class: `sev ${f.severity}` }, f.severity), f.title, badge),
      el("blockquote", {}, `“${f.quote}”`),
      el("p", {}, f.explanation),
      el("p", {}, el("strong", {}, "Why it matters: "), f.why_it_matters),
      el("p", {}, el("strong", {}, "What to do: "), f.what_to_do),
    );
  });
  if (!a.risk_flags.length) $("flags").replaceChildren(el("p", { class: "muted" }, "No risky clauses found."));

  fill("options", a.your_options, (o) => el("li", {}, o));
  fill("steps", a.next_steps, (s) => el("li", {}, s.step, " ", el("span", { class: "by" }, `(${s.by_when})`)));
  const laws = fill("laws", a.laws_mentioned, (l) => el("li", {}, el("strong", {}, l.name), el("div", { class: "muted small" }, l.plain_meaning)));
  $("laws-card").classList.toggle("hidden", laws === 0);
  fill("lawyer", a.questions_for_a_lawyer, (q) => el("li", {}, q));
  const missing = fill("missing", a.missing_or_unclear, (m) => el("li", {}, m));
  $("missing-card").classList.toggle("hidden", missing === 0);

  $("chat").replaceChildren();
  $("reply").classList.add("hidden");
  $("results").classList.remove("hidden");
  $("results").scrollIntoView({ behavior: "smooth" });
}

// ---- follow-up questions ----------------------------------------------

$("ask-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = $("question").value.trim();
  if (!q || !state.sessionId) return;
  $("question").value = "";
  $("chat").append(el("div", { class: "msg user" }, q));
  const pending = el("div", { class: "msg assistant muted" }, "Thinking…");
  $("chat").append(pending);
  try {
    const data = await api("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: state.sessionId, question: q, history: state.history }),
    });
    pending.className = "msg assistant";
    pending.textContent = data.answer;
    state.history.push({ role: "user", content: q }, { role: "assistant", content: data.answer });
  } catch (err) {
    pending.textContent = err.message;
  }
});

// ---- reply draft -------------------------------------------------------

$("reply-btn").addEventListener("click", async () => {
  if (!state.sessionId) return;
  $("reply-btn").disabled = true;
  $("reply-btn").textContent = "Drafting…";
  try {
    const d = await api("/api/reply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: state.sessionId, my_side: $("my-side").value }),
    });
    $("reply-subject").textContent = d.subject;
    $("reply-body").textContent = d.body;
    fill("reply-notes", d.notes_for_you, (n) => el("li", {}, n));
    $("reply").classList.remove("hidden");
  } catch (err) {
    showError(err.message);
  } finally {
    $("reply-btn").disabled = false;
    $("reply-btn").textContent = "Draft my reply";
  }
});

$("copy-reply").addEventListener("click", async () => {
  await navigator.clipboard.writeText(`${$("reply-subject").textContent}\n\n${$("reply-body").textContent}`);
  $("copy-reply").textContent = "Copied!";
  setTimeout(() => ($("copy-reply").textContent = "Copy"), 1500);
});

init().catch((err) => showError(err.message));

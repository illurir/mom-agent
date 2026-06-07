// ── Shared state (persisted in sessionStorage) ───────────────────────────────
const state = {
  get: (k) => { try { return JSON.parse(sessionStorage.getItem(k)); } catch { return null; } },
  set: (k, v) => sessionStorage.setItem(k, JSON.stringify(v)),
};

// ── Page router ───────────────────────────────────────────────────────────────
const page = window.location.pathname;

if (page === "/" || page === "/index.html") initHome();
else if (page === "/preview")              initPreview();
else if (page === "/result")               initResult();

// ═══════════════════════════════════════════════════════════════════════════════
// HOME PAGE
// ═══════════════════════════════════════════════════════════════════════════════
async function initHome() {
  // Check auth
  const authRes = await fetch("/auth/status").then(r => r.json());
  const authMsg  = document.getElementById("auth-status-msg");
  const btnLogin = document.getElementById("btn-login");
  const gmailCard = document.getElementById("gmail-card");
  const tier2 = document.getElementById("tier2-card");
  const tier3 = document.getElementById("tier3-card");

  if (authRes.authenticated) {
    authMsg.innerHTML = '<span class="badge badge-green">Connected</span>';
    gmailCard.style.display = "block";
  } else {
    authMsg.innerHTML = '<span class="badge badge-red">Not connected</span> — connect Gmail or use a fallback below.';
    btnLogin.style.display = "inline-block";
    tier2.classList.add("visible");
    tier3.classList.add("visible");
  }

  // Connect Gmail button
  btnLogin.addEventListener("click", async () => {
    btnLogin.disabled = true;
    btnLogin.textContent = "Opening browser…";
    const res = await fetch("/auth/login").then(r => r.json());
    if (res.status === "authenticated") location.reload();
    else {
      authMsg.innerHTML = `<span class="error-msg">${res.detail || "Auth failed"}</span>`;
      btnLogin.disabled = false;
      btnLogin.textContent = "Connect Gmail";
    }
  });

  // Fetch Gmail transcripts
  document.getElementById("btn-fetch").addEventListener("click", async () => {
    const days = document.getElementById("days-input").value;
    const status = document.getElementById("fetch-status");
    const list   = document.getElementById("meeting-list");
    status.textContent = "Fetching…";
    list.innerHTML = "";

    const res = await fetch(`/transcripts?days=${days}`).then(r => r.json());
    if (res.tier === 2) {
      status.textContent = res.message;
      tier2.classList.add("visible");
      tier3.classList.add("visible");
      return;
    }
    if (!res.emails.length) {
      status.textContent = res.message || "No unprocessed transcripts found.";
      return;
    }
    status.textContent = `Found ${res.emails.length} transcript(s).`;
    res.emails.forEach(email => {
      const li = document.createElement("li");
      li.innerHTML = `
        <div class="meeting-info">
          <strong>${email.title || email.subject}</strong>
          <br/><small>${email.date}</small>
        </div>
        <button class="btn-primary btn-generate" data-email='${JSON.stringify(email)}'>Generate MOM</button>
      `;
      list.appendChild(li);
    });

    list.querySelectorAll(".btn-generate").forEach(btn => {
      btn.addEventListener("click", async () => {
        const email = JSON.parse(btn.dataset.email);
        btn.disabled = true;
        btn.textContent = "Downloading…";
        const dl = await fetch("/transcripts/from-email", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email_id: email.id, subject: email.subject, date: email.date, title: email.title }),
        }).then(r => r.json());
        if (dl.transcript_id) {
          state.set("transcript_id", dl.transcript_id);
          await goToPreview(dl.transcript_id);
        } else {
          btn.textContent = dl.detail || "Error";
        }
      });
    });
  });

  // Tier 2: Google Doc URL
  document.getElementById("btn-gdoc").addEventListener("click", async () => {
    const url = document.getElementById("gdoc-url-input").value.trim();
    const status = document.getElementById("gdoc-status");
    if (!url) { status.textContent = "Please enter a URL."; return; }
    status.textContent = "Downloading…";
    const res = await fetch("/transcripts/from-url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    }).then(r => r.json());
    if (res.transcript_id) {
      state.set("transcript_id", res.transcript_id);
      await goToPreview(res.transcript_id);
    } else {
      status.textContent = res.detail || "Failed to download transcript.";
      document.getElementById("tier3-card").classList.add("visible");
    }
  });

  // Tier 3: File upload
  document.getElementById("btn-upload").addEventListener("click", async () => {
    const file = document.getElementById("file-input").files[0];
    const status = document.getElementById("upload-status");
    if (!file) { status.textContent = "Please select a file."; return; }
    status.textContent = "Uploading…";
    const form = new FormData();
    form.append("file", file);
    const res = await fetch("/transcripts/upload", { method: "POST", body: form }).then(r => r.json());
    if (res.transcript_id) {
      state.set("transcript_id", res.transcript_id);
      await goToPreview(res.transcript_id);
    } else {
      status.textContent = res.detail || "Upload failed.";
    }
  });
}

async function goToPreview(transcriptId) {
  // Kick off preview fetch, navigate when ready
  const res = await fetch(`/transcripts/${transcriptId}/preview`).then(r => r.json());
  state.set("preview", res);
  window.location.href = "/preview";
}

// ═══════════════════════════════════════════════════════════════════════════════
// PREVIEW PAGE
// ═══════════════════════════════════════════════════════════════════════════════
async function initPreview() {
  const preview = state.get("preview");
  const transcriptId = state.get("transcript_id");
  if (!preview || !transcriptId) { window.location.href = "/"; return; }

  // Financial warning
  if (preview.financial_scan.has_sensitive_content) {
    const warn = document.getElementById("financial-warning");
    const list = document.getElementById("financial-findings");
    warn.style.display = "block";
    preview.financial_scan.findings.forEach(f => {
      const li = document.createElement("li");
      li.textContent = `[${f.category}] ${f.timestamp ? f.timestamp + " — " : ""}${f.excerpt}`;
      list.appendChild(li);
    });
    document.getElementById("btn-redact").addEventListener("click", () => {
      state.set("redact_financial", true);
      warn.style.display = "none";
    });
    document.getElementById("btn-keep").addEventListener("click", () => {
      state.set("redact_financial", false);
      warn.style.display = "none";
    });
  }

  // Acts
  document.getElementById("act-count").textContent = `Estimated acts: ${preview.acts.length}`;
  const actsList = document.getElementById("acts-list");
  preview.acts.forEach(act => {
    const li = document.createElement("li");
    li.innerHTML = `<strong>${act.title}</strong><br/><span style="font-size:0.85rem;color:#555">${act.synopsis}</span>`;
    actsList.appendChild(li);
  });

  // Todos
  document.getElementById("todo-count").textContent = `Estimated todos: ${preview.todos.length}`;
  const todosList = document.getElementById("todos-list");
  preview.todos.forEach(todo => {
    const div = document.createElement("div");
    div.className = "todo-card";
    div.innerHTML = `
      <div class="todo-task">${todo.task}</div>
      <div class="todo-meta">Owner: ${todo.owner || "unknown"}</div>
    `;
    todosList.appendChild(div);
  });

  // Confirm
  document.getElementById("btn-confirm").addEventListener("click", async () => {
    const btn = document.getElementById("btn-confirm");
    const status = document.getElementById("confirm-status");
    btn.disabled = true;
    btn.textContent = "Generating MOM…";
    status.textContent = "This may take 20–40 seconds…";

    const redact = state.get("redact_financial") || false;
    const res = await fetch("/mom/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript_id: transcriptId, confirmed: true, redact_financial: redact }),
    }).then(r => r.json());

    if (res.filename) {
      state.set("mom", res);
      window.location.href = "/result";
    } else {
      status.textContent = res.detail || "Generation failed.";
      btn.disabled = false;
      btn.textContent = "Looks good — Generate MOM";
    }
  });

  document.getElementById("btn-back").addEventListener("click", () => window.location.href = "/");
}

// ═══════════════════════════════════════════════════════════════════════════════
// RESULT PAGE
// ═══════════════════════════════════════════════════════════════════════════════
function initResult() {
  const mom = state.get("mom");
  if (!mom) { window.location.href = "/"; return; }

  document.getElementById("mom-filename").textContent = mom.filename;
  document.getElementById("mom-content").textContent = mom.content;

  // Render todos as highlighted cards
  const container = document.getElementById("todos-container");
  if (mom.todos && mom.todos.length) {
    mom.todos.forEach(todo => {
      const div = document.createElement("div");
      div.className = "todo-card";
      div.innerHTML = `
        <div class="todo-task">☐ ${todo.task}</div>
        <div class="todo-meta">
          ${todo.author ? `<strong>Owner:</strong> ${todo.author}` : ""}
          ${todo.deadline ? ` &nbsp;·&nbsp; <strong>Deadline:</strong> ${todo.deadline}` : ""}
        </div>
      `;
      container.appendChild(div);
    });
  } else {
    container.textContent = "No action items found.";
  }

  // Download
  document.getElementById("btn-download").addEventListener("click", () => {
    const blob = new Blob([mom.content], { type: "text/markdown" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = mom.filename;
    a.click();
  });

  document.getElementById("btn-home").addEventListener("click", () => window.location.href = "/");
}

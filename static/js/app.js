// ---------------------------------------------------------------------------
// Theme (default light, persisted in localStorage)
// ---------------------------------------------------------------------------
(function () {
  const saved = localStorage.getItem("nxvora-theme");
  if (saved === "dark") document.documentElement.classList.add("dark");
})();

function toggleTheme() {
  const root = document.documentElement;
  root.classList.toggle("dark");
  localStorage.setItem("nxvora-theme", root.classList.contains("dark") ? "dark" : "light");
}

function toggleSidebar() {
  document.getElementById("nx-sidebar").classList.toggle("-translate-x-full");
}

function toggleDropdown(id) {
  document.querySelectorAll("[data-dropdown]").forEach((el) => {
    if (el.id !== id) el.classList.add("hidden");
  });
  document.getElementById(id).classList.toggle("hidden");
}

document.addEventListener("click", function (e) {
  if (!e.target.closest("[data-dropdown-trigger]") && !e.target.closest("[data-dropdown]")) {
    document.querySelectorAll("[data-dropdown]").forEach((el) => el.classList.add("hidden"));
  }
});

// ---------------------------------------------------------------------------
// Toast helper
// ---------------------------------------------------------------------------
function nxToast(message, kind = "info") {
  const wrap = document.getElementById("nx-toast-wrap");
  if (!wrap) return;
  const colors = {
    info: "border-l-4", success: "border-l-4", error: "border-l-4", warning: "border-l-4",
  };
  const dot = { info: "var(--accent-2)", success: "var(--success)", error: "var(--danger)", warning: "var(--warning)" }[kind] || "var(--accent)";
  const el = document.createElement("div");
  el.className = "toast-in surface rounded-xl px-4 py-3 shadow-lg flex items-start gap-3 max-w-sm";
  el.style.borderLeft = `3px solid ${dot}`;
  el.innerHTML = `<span class="text-sm">${message}</span>`;
  wrap.appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transition = "opacity .3s"; setTimeout(() => el.remove(), 300); }, 6000);
}

// ---------------------------------------------------------------------------
// Meeting reminder notifications — polls every 30s
// ---------------------------------------------------------------------------
let __notifiedIds = new Set();

function pollNotifications() {
  fetch("/api/notifications/")
    .then((r) => r.json())
    .then((data) => {
      (data.notifications || []).forEach((n) => {
        if (__notifiedIds.has(n.id)) return;
        __notifiedIds.add(n.id);
        nxToast(`📅 <strong>${n.subject}</strong> starts in ${n.minutes_until} min${n.location ? " · " + n.location : ""}`, "warning");
        playChime();
        if (window.Notification && Notification.permission === "granted") {
          new Notification("Upcoming meeting", { body: `${n.subject} starts in ${n.minutes_until} min` });
        }
      });
    })
    .catch(() => {});
}

function playChime() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.type = "sine"; o.frequency.value = 880;
    g.gain.setValueAtTime(0.0001, ctx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.15, ctx.currentTime + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.4);
    o.connect(g); g.connect(ctx.destination);
    o.start(); o.stop(ctx.currentTime + 0.4);
  } catch (e) {}
}

if (window.Notification && Notification.permission === "default") {
  document.addEventListener("click", function once() {
    Notification.requestPermission();
    document.removeEventListener("click", once);
  }, { once: true });
}

document.addEventListener("DOMContentLoaded", function () {
  if (document.body.dataset.signedIn === "1") {
    pollNotifications();
    setInterval(pollNotifications, 30000);
    pollAgentStatus();
    setInterval(pollAgentStatus, 10000);
  }
});

// ---------------------------------------------------------------------------
// Agent status — polls the REAL in-memory thread state (not the possibly
// stale DB flag rendered at page load) so the sidebar/topbar never lies
// about whether the agent is actually watching the inbox.
// ---------------------------------------------------------------------------
let __lastAgentError = "";

function pollAgentStatus() {
  fetch("/api/status/")
    .then((r) => r.json())
    .then((data) => {
      const running = !!data.is_running;

      const btn = document.getElementById("nx-agent-btn");
      const label = document.getElementById("nx-agent-btn-label");
      const action = document.getElementById("nx-agent-action");
      const topbarDot = document.getElementById("nx-topbar-dot");
      const topbarLabel = document.getElementById("nx-topbar-label");

      if (btn && label && action) {
        action.value = running ? "stop" : "start";
        if (running) {
          btn.classList.remove("btn-primary");
          btn.style.background = "rgba(224,64,92,.12)";
          btn.style.color = "var(--danger)";
          label.textContent = "Stop Agent";
        } else {
          btn.classList.add("btn-primary");
          btn.style.background = "";
          btn.style.color = "";
          label.textContent = "▶ Run Agent";
        }
      }

      if (topbarDot) topbarDot.classList.toggle("idle", !running);
      if (topbarLabel) topbarLabel.textContent = running ? "Agent live — watching inbox" : "Agent idle";

      if (data.last_error && data.last_error !== __lastAgentError) {
        __lastAgentError = data.last_error;
        nxToast(`⚠ Agent error: ${data.last_error}`, "error");
      }
    })
    .catch(() => {});
}
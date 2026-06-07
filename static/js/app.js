// Live updates for the event detail page: message board + participant counter.
// Both poll the Django backend on an interval, satisfying the "repeated
// networking" requirement. Everything degrades gracefully without JS — the
// page is fully usable through normal form submissions.

(function () {
  "use strict";

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  // ── Message board poller ───────────────────────────────────────────────
  const board = document.getElementById("board");
  if (board) {
    const eventId = board.dataset.event;

    function appendMessage(msg) {
      const empty = document.getElementById("board-empty");
      if (empty) empty.remove();

      const el = document.createElement("div");
      el.className = "board-msg" + (msg.is_mine ? " mine" : "");
      el.innerHTML =
        '<div class="meta"><span>' +
        escapeHtml(msg.sender) +
        "</span><span>" +
        escapeHtml(msg.timestamp) +
        "</span></div><div>" +
        escapeHtml(msg.content) +
        "</div>";
      board.appendChild(el);
      board.scrollTop = board.scrollHeight;
    }

    function pollMessages() {
      const after = board.dataset.last || 0;
      fetch("/events/" + eventId + "/messages/json/?after=" + after, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
      })
        .then(function (r) {
          return r.ok ? r.json() : Promise.reject(r.status);
        })
        .then(function (data) {
          (data.messages || []).forEach(function (msg) {
            appendMessage(msg);
            board.dataset.last = msg.id;
          });
        })
        .catch(function () {
          /* network hiccup — try again on the next tick */
        });
    }

    board.scrollTop = board.scrollHeight;
    setInterval(pollMessages, 7000);
  }

  // ── Participant counter poller ─────────────────────────────────────────
  const meter = document.getElementById("participant-meter");
  if (meter) {
    const eventId = meter.dataset.event;
    const countEl = meter.querySelector("[data-rsvp-count]");
    const barEl = meter.querySelector("[data-rsvp-bar]");

    function pollCount() {
      fetch("/events/" + eventId + "/rsvp-count/")
        .then(function (r) {
          return r.ok ? r.json() : Promise.reject(r.status);
        })
        .then(function (data) {
          if (countEl) countEl.textContent = data.rsvp_count;
          if (barEl) barEl.style.width = data.fill_percent + "%";
        })
        .catch(function () {});
    }

    setInterval(pollCount, 10000);
  }
})();

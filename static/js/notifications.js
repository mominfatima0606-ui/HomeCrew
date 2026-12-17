(() => {
  document.addEventListener("DOMContentLoaded", () => {
    if (document.body.dataset.authenticated !== "1") return;

    const listEl = document.getElementById("notif-list");
    const badgeEl = document.getElementById("notif-badge");
    const markAllBtn = document.getElementById("mark-all-read-btn");
    const pushBtn = document.getElementById("enable-browser-push-btn");
    let highestId = 0;

    async function fetchNotifications() {
      try {
        const res = await fetch("/api/notifications");
        if (!res.ok) return;
        const data = await res.json();
        renderNotifications(data.notifications, data.unread_count);
      } catch (_) {}
    }

    function renderNotifications(items, unreadCount) {
      if (badgeEl) {
        badgeEl.textContent = unreadCount;
        badgeEl.hidden = unreadCount <= 0;
      }
      if (!listEl) return;
      if (!items.length) {
        listEl.innerHTML = '<p class="hint" style="padding:1rem;">No notifications yet.</p>';
        return;
      }
      highestId = Math.max(highestId, ...items.map((n) => n.id));
      listEl.innerHTML = items
        .map(
          (n) => `
          <a href="${window.escapeHtml(n.link_url)}" class="notif-item ${n.is_read ? "" : "unread"}">
            <strong style="display:block;font-size:0.9rem;">${window.escapeHtml(n.title)}</strong>
            <span style="display:block;font-size:0.84rem;color:var(--ink-muted);">${window.escapeHtml(n.message)}</span>
            <small class="hint">${window.escapeHtml(n.created_at)}</small>
          </a>`
        )
        .join("");
    }

    if (markAllBtn) {
      markAllBtn.addEventListener("click", async () => {
        await fetch("/api/notifications/read", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRFToken": window.HelperHubCSRF() },
          body: JSON.stringify({}),
        });
        fetchNotifications();
      });
    }

    if (pushBtn) {
      const updatePushLabel = () => {
        if (!("Notification" in window)) {
          pushBtn.disabled = true;
          pushBtn.textContent = "Unsupported";
          return;
        }
        if (Notification.permission === "granted") {
          pushBtn.textContent = "Alerts On";
        } else if (Notification.permission === "denied") {
          pushBtn.textContent = "Blocked";
        } else {
          pushBtn.textContent = "Enable Alerts";
        }
      };
      updatePushLabel();

      pushBtn.addEventListener("click", async () => {
        if (!("Notification" in window)) return;
        const perm = await Notification.requestPermission();
        updatePushLabel();
        if (perm === "granted") {
          new Notification("HomeCrew Alerts Enabled", {
            body: "You will receive live booking, tracking, and chat alerts.",
          });
        }
      });
    }

    function connectStream() {
      if (!("EventSource" in window)) {
        setInterval(fetchNotifications, 8000);
        return;
      }
      const es = new EventSource(`/api/notifications/stream?last_id=${highestId}`);
      es.onmessage = (event) => {
        try {
          const newItems = JSON.parse(event.data);
          if (Array.isArray(newItems) && newItems.length) {
            newItems.forEach((n) => {
              highestId = Math.max(highestId, n.id);
              window.showToast(n.title, n.message);
              if ("Notification" in window && Notification.permission === "granted") {
                new Notification(n.title, { body: n.message });
              }
            });
            fetchNotifications();
          }
        } catch (_) {}
      };
      es.onerror = () => {
        es.close();
        setTimeout(connectStream, 4000);
      };
    }

    fetchNotifications().then(() => connectStream());
  });
})();

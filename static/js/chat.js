(() => {
  document.addEventListener("DOMContentLoaded", () => {
    const box = document.getElementById("chat-messages");
    const form = document.getElementById("chat-send-form");
    const textInput = document.getElementById("chat-text");
    const imageInput = document.getElementById("chat-image");
    const micBtn = document.getElementById("chat-mic-btn");
    if (!box || !form) return;

    if (micBtn && textInput) {
      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      let recognition = null;
      let listening = false;
      const speechLocaleMap = { en: "en-IN", hi: "hi-IN", mr: "mr-IN", es: "es-ES", fr: "fr-FR", de: "de-DE", ar: "ar-SA" };
      const stopMic = () => {
        listening = false;
        micBtn.classList.remove("mic-listening");
        micBtn.setAttribute("aria-pressed", "false");
      };
      micBtn.addEventListener("click", () => {
        if (!SpeechRec) {
          window.showToast("Voice Input", "Speech recognition is not supported in this browser. Please type or use Chrome/Edge.");
          return;
        }
        if (listening && recognition) {
          recognition.stop();
          stopMic();
          return;
        }
        recognition = new SpeechRec();
        const lang = window.HelperHubI18n ? window.HelperHubI18n.getLang() : "en";
        recognition.lang = speechLocaleMap[lang] || "en-IN";
        recognition.interimResults = true;
        listening = true;
        micBtn.classList.add("mic-listening");
        micBtn.setAttribute("aria-pressed", "true");
        recognition.onresult = (event) => {
          let t = "";
          for (let i = 0; i < event.results.length; i++) t += event.results[i][0].transcript;
          textInput.value = t.trim();
        };
        recognition.onerror = () => {
          stopMic();
          window.showToast("Microphone", "Could not access microphone. Please check permissions.");
        };
        recognition.onend = () => stopMic();
        recognition.start();
      });
    }

    const bookingId = box.dataset.bookingId;
    const currentUserId = Number(box.dataset.userId);
    let lastId = Number(box.dataset.lastId || 0);
    box.scrollTop = box.scrollHeight;

    function appendMessage(m) {
      if (box.querySelector(`[data-msg-id="${m.id}"]`)) return;
      document.getElementById("chat-empty")?.remove();
      lastId = Math.max(lastId, m.id);
      const mine = Number(m.sender_id) === currentUserId;
      const imgHtml = m.image_path
        ? `<img src="${window.escapeHtml(m.image_path)}" alt="Shared attachment" style="max-inline-size:240px;border-radius:10px;margin-block-end:0.35rem;">`
        : "";
      const textHtml = m.message_text ? `<div>${window.escapeHtml(m.message_text)}</div>` : "";
      const senderHtml = mine ? "" : `<div class="wa-bubble-sender">${window.escapeHtml(m.sender_name)}</div>`;
      const ticksHtml = mine ? `<span aria-hidden="true" style="color:#53bdeb;font-weight:700;">✓✓</span>` : "";
      box.insertAdjacentHTML(
        "beforeend",
        `<div class="wa-bubble ${mine ? "mine" : ""}" data-msg-id="${m.id}">
          ${senderHtml}
          ${imgHtml}
          ${textHtml}
          <div class="wa-bubble-meta">
            <time>${window.escapeHtml(m.created_at)}</time>
            ${ticksHtml}
          </div>
        </div>`
      );
      box.scrollTop = box.scrollHeight;
    }

    textInput?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        form.requestSubmit();
      }
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!textInput.value.trim() && !imageInput.files.length) return;
      const fd = new FormData(form);
      const res = await fetch(`/api/chat/${bookingId}/messages`, {
        method: "POST",
        headers: { "X-CSRFToken": window.HelperHubCSRF() },
        body: fd,
      });
      const data = await res.json();
      if (res.ok && data.message) {
        appendMessage(data.message);
        textInput.value = "";
        imageInput.value = "";
      } else {
        window.showToast("Chat Error", data.error || "Could not send message.");
      }
    });

    function startStream() {
      if (!("EventSource" in window)) {
        setInterval(async () => {
          const r = await fetch(`/api/chat/${bookingId}/messages?after_id=${lastId}`);
          if (r.ok) {
            const d = await r.json();
            (d.messages || []).forEach(appendMessage);
          }
        }, 3500);
        return;
      }
      const es = new EventSource(`/api/chat/${bookingId}/stream?last_id=${lastId}`);
      es.onmessage = (event) => {
        try {
          const msgs = JSON.parse(event.data);
          msgs.forEach(appendMessage);
        } catch (_) {}
      };
      es.onerror = () => {
        es.close();
        setTimeout(startStream, 3000);
      };
    }

    startStream();
  });
})();

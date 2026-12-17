(() => {
  document.addEventListener("DOMContentLoaded", () => {
    const analyzeForm = document.getElementById("ai-analyze-form");
    const resultBox = document.getElementById("ai-result-box");
    const catSelect = document.getElementById("ai-cat");
    const descInput = document.getElementById("ai-desc");
    let detectedCategorySlug = "";
    let detectedTopic = "";

    if (analyzeForm) {
      analyzeForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const submitBtn = document.getElementById("ai-submit-btn");
        submitBtn.disabled = true;
        submitBtn.textContent = "Analyzing...";

        try {
          const fd = new FormData(analyzeForm);
          const res = await fetch("/api/ai/analyze", {
            method: "POST",
            headers: { "X-CSRFToken": window.HelperHubCSRF() },
            body: fd,
          });
          const data = await res.json();
          if (!res.ok) {
            window.showToast("AI Analysis", data.error || "Unable to analyze issue.");
            return;
          }

          const a = data.analysis;
          detectedCategorySlug = a.category_slug;
          detectedTopic = a.category_slug;
          document.getElementById("ai-mode-badge").textContent = a.mode_label;
          document.getElementById("ai-problem-title").textContent = `Problem: ${a.problem}`;
          document.getElementById("ai-rec-service").textContent = `${a.recommended_service} (${a.urgency} Urgency)`;
          document.getElementById("ai-labour-cost").textContent = a.estimated_labour;
          document.getElementById("ai-materials").textContent = a.possible_materials;
          document.getElementById("ai-total-cost").textContent = a.estimated_total;
          document.getElementById("ai-safety").textContent = a.safety_tip + (a.image_hint ? ` (${a.image_hint})` : "");

          const solList = document.getElementById("ai-solutions-list");
          solList.innerHTML = a.solutions.map((s) => `<li>${window.escapeHtml(s)}</li>`).join("");

          const helpersBox = document.getElementById("ai-helpers-list");
          if (data.recommended_helpers?.length) {
            helpersBox.innerHTML = data.recommended_helpers
              .map(
                (h) => `
                <div class="card" style="padding:0.85rem;display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;">
                  <div>
                    <strong>${window.escapeHtml(h.name)}</strong>
                    <div class="hint">★ ${h.rating.toFixed(1)} &bull; ${h.experience} yrs &bull; ${h.distance_km} km &bull; ₹${Math.round(h.charge)}/${h.charge_type}</div>
                  </div>
                  <a href="/book/${h.id}?category=${encodeURIComponent(a.category_slug)}&description=${encodeURIComponent(descInput.value)}" class="btn btn-primary btn-sm">Book Helper</a>
                </div>`
              )
              .join("");
          } else {
            helpersBox.innerHTML = '<p class="hint">No helpers found for this category.</p>';
          }

          resultBox.hidden = false;
        } finally {
          submitBtn.disabled = false;
          submitBtn.textContent = "Analyze Problem";
        }
      });
    }

    const chatForm = document.getElementById("ai-chat-form");
    const chatInput = document.getElementById("ai-chat-input");
    const chatLog = document.getElementById("ai-chat-log");
    const chatPhoto = document.getElementById("ai-chat-photo");
    const chatPhotoName = document.getElementById("ai-chat-photo-name");
    const chatLinkToggle = document.getElementById("ai-chat-link-toggle");
    const chatLinkWrap = document.getElementById("ai-chat-link-wrap");
    const chatLinkInput = document.getElementById("ai-chat-link");

    chatPhoto?.addEventListener("change", () => {
      chatPhotoName.textContent = chatPhoto.files?.[0]?.name ? `Attached: ${chatPhoto.files[0].name}` : "";
    });

    chatLinkToggle?.addEventListener("click", () => {
      const hidden = chatLinkWrap.hidden;
      chatLinkWrap.hidden = !hidden;
      chatLinkToggle.setAttribute("aria-expanded", hidden ? "true" : "false");
      if (hidden) chatLinkInput?.focus();
    });

    const micBtn = document.getElementById("ai-chat-mic");
    if (micBtn && chatInput) {
      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      let recognition = null;
      let listening = false;
      const speechLocaleMap = {
        en: "en-IN",
        hi: "hi-IN",
        mr: "mr-IN",
        ta: "ta-IN",
        te: "te-IN",
        bn: "bn-IN",
        gu: "gu-IN",
        kn: "kn-IN",
        ml: "ml-IN",
        pa: "pa-IN",
        ur: "ur-PK",
        es: "es-ES",
        fr: "fr-FR",
        de: "de-DE",
        ar: "ar-SA",
      };

      const stopListening = () => {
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
          stopListening();
          return;
        }
        recognition = new SpeechRec();
        const lang = window.HelperHubI18n ? window.HelperHubI18n.getLang() : "en";
        recognition.lang = speechLocaleMap[lang] || "en-IN";
        recognition.interimResults = true;
        recognition.maxAlternatives = 1;

        listening = true;
        micBtn.classList.add("mic-listening");
        micBtn.setAttribute("aria-pressed", "true");

        recognition.onresult = (event) => {
          let transcript = "";
          for (let i = 0; i < event.results.length; i++) {
            transcript += event.results[i][0].transcript;
          }
          chatInput.value = transcript.trim();
        };
        recognition.onerror = () => {
          stopListening();
          window.showToast("Microphone", "Could not access microphone. Please check browser mic permissions.");
        };
        recognition.onend = () => stopListening();
        recognition.start();
      });
    }

    if (chatForm && chatInput && chatLog) {
      chatForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const question = chatInput.value.trim();
        const linkVal = chatLinkInput?.value.trim() || "";
        const hasPhoto = Boolean(chatPhoto?.files?.length);
        if (!question && !hasPhoto && !linkVal) {
          window.showToast("AI Assistant", "Type a question, upload a photo, or attach a link.");
          return;
        }

        const userParts = [];
        if (question) userParts.push(`<div>${window.escapeHtml(question)}</div>`);
        if (hasPhoto) userParts.push(`<div class="hint" style="color:inherit;opacity:0.9;">Photo: ${window.escapeHtml(chatPhoto.files[0].name)}</div>`);
        if (linkVal) userParts.push(`<div><a href="${window.escapeHtml(linkVal)}" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline;">${window.escapeHtml(linkVal)}</a></div>`);

        chatLog.insertAdjacentHTML("beforeend", `<div class="chat-bubble mine">${userParts.join("")}</div>`);
        chatLog.scrollTop = chatLog.scrollHeight;

        const lang = window.HelperHubI18n ? window.HelperHubI18n.getLang() : "en";
        const fd = new FormData();
        fd.append("question", question);
        fd.append("category_slug", detectedCategorySlug || (catSelect ? catSelect.value : ""));
        fd.append("topic", detectedTopic);
        fd.append("link_url", linkVal);
        fd.append("lang", lang);
        if (hasPhoto) fd.append("image", chatPhoto.files[0]);

        chatInput.value = "";
        if (chatLinkInput) chatLinkInput.value = "";
        if (chatPhoto) chatPhoto.value = "";
        if (chatPhotoName) chatPhotoName.textContent = "";

        const res = await fetch("/api/ai/chat", {
          method: "POST",
          headers: { "X-CSRFToken": window.HelperHubCSRF() },
          body: fd,
        });
        const data = await res.json();
        if (data.detected_category) detectedCategorySlug = data.detected_category;
        if (data.detected_topic) detectedTopic = data.detected_topic;

        const imgHtml = data.image_path
          ? `<img src="${window.escapeHtml(data.image_path)}" alt="Uploaded problem photo" style="max-inline-size:180px;border-radius:8px;margin-block-end:0.45rem;">`
          : "";
        chatLog.insertAdjacentHTML(
          "beforeend",
          `<div class="chat-bubble" style="white-space:pre-line;">${imgHtml}${window.escapeHtml(data.reply || "Please describe your issue.")}</div>`
        );
        chatLog.scrollTop = chatLog.scrollHeight;
      });
    }
  });
})();

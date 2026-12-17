(() => {
  window.HelperHubCSRF = () => document.querySelector('meta[name="csrf-token"]')?.content || "";

  window.showToast = (title, message) => {
    const container = document.getElementById("toast-container");
    if (!container) return;
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.innerHTML = `<strong>${escapeHtml(title)}</strong><div style="font-size:0.88rem;opacity:0.9;margin-top:0.2rem;">${escapeHtml(message)}</div>`;
    container.append(toast);
    setTimeout(() => toast.remove(), 5500);
  };

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str ?? "";
    return div.innerHTML;
  }
  window.escapeHtml = escapeHtml;

  document.addEventListener("DOMContentLoaded", () => {
    // 1. Mobile navigation toggle
    const mobileBtn = document.getElementById("mobile-menu-toggle");
    const navList = document.getElementById("primary-nav-list");
    if (mobileBtn && navList) {
      mobileBtn.addEventListener("click", () => {
        const open = navList.classList.toggle("open");
        mobileBtn.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }

    // 2. Password visibility toggles
    document.querySelectorAll("[data-toggle-pw]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = document.getElementById(btn.dataset.togglePw);
        if (!input) return;
        const showing = input.type === "text";
        input.type = showing ? "password" : "text";
        btn.setAttribute("aria-pressed", showing ? "false" : "true");
        btn.textContent = showing ? "Show" : "Hide";
      });
    });

    // 3. Login role tabs & demo quick-fill buttons
    const roleTabs = document.querySelectorAll(".role-tab");
    const expectedRoleInput = document.getElementById("expected-role");
    roleTabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        roleTabs.forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        if (expectedRoleInput) expectedRoleInput.value = tab.dataset.role;
      });
    });

    document.querySelectorAll(".demo-fill-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const emailEl = document.getElementById("login-email");
        const pwEl = document.getElementById("login-pw");
        if (emailEl) {
          emailEl.value = btn.dataset.email;
          emailEl.dispatchEvent(new Event("input", { bubbles: true }));
        }
        if (pwEl) {
          pwEl.value = btn.dataset.pw;
          pwEl.dispatchEvent(new Event("input", { bubbles: true }));
        }
        if (expectedRoleInput) expectedRoleInput.value = btn.dataset.role;
        roleTabs.forEach((t) => t.classList.toggle("active", t.dataset.role === btn.dataset.role));
      });
    });

    // 4. Native <dialog> fallback for command/commandfor & closedby="any"
    if (!("commandForElement" in HTMLButtonElement.prototype)) {
      document.querySelectorAll("button[command][commandfor]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const dlg = document.getElementById(btn.getAttribute("commandfor"));
          if (!dlg) return;
          if (btn.getAttribute("command") === "show-modal") dlg.showModal();
          if (btn.getAttribute("command") === "close") dlg.close();
        });
      });
    }

    if (!("closedBy" in HTMLDialogElement.prototype)) {
      document.querySelectorAll('dialog[closedby="any"]').forEach((dialog) => {
        dialog.addEventListener("click", (event) => {
          if (event.target !== dialog) return;
          const r = dialog.getBoundingClientRect();
          const inside = r.top <= event.clientY && event.clientY <= r.bottom && r.left <= event.clientX && event.clientX <= r.right;
          if (!inside) dialog.close();
        });
      });
    }

    // 5. Accessible form validation: sync aria-invalid & error descriptions after interaction
    const syncAria = (el) => {
      if (!el.matches?.("input, select, textarea") || !el.willValidate) return;
      let invalid = false;
      try {
        invalid = el.matches(":user-invalid");
      } catch (_) {
        invalid = el.classList.contains("user-invalid-fallback");
      }
      el.setAttribute("aria-invalid", invalid ? "true" : "false");
      const errId = el.dataset.error;
      if (errId) {
        const ids = (el.getAttribute("aria-describedby") || "").split(/\s+/).filter((id) => id && id !== errId);
        if (invalid) ids.push(errId);
        if (ids.length) el.setAttribute("aria-describedby", ids.join(" "));
        else el.removeAttribute("aria-describedby");
      }
    };

    document.querySelectorAll("input, select, textarea").forEach((el) => {
      if (el.willValidate) el.setAttribute("aria-invalid", "false");
    });
    document.addEventListener("blur", (e) => syncAria(e.target), true);
    document.addEventListener("input", (e) => {
      if (e.target.hasAttribute("aria-invalid")) syncAria(e.target);
    });
    document.addEventListener("invalid", (e) => {
      e.target.classList.add("user-invalid-fallback");
      syncAria(e.target);
    }, true);

    // 6. Homepage live search suggestions dropdown
    const heroInput = document.getElementById("hero-q");
    const heroSuggestions = document.getElementById("hero-search-suggestions");
    const heroCat = document.getElementById("hero-cat");
    const heroForm = document.getElementById("hero-search-form");
    if (heroInput && heroSuggestions) {
      let debounceTimer = null;
      let activeIdx = -1;
      let currentItems = [];

      const closeSuggestions = () => {
        heroSuggestions.hidden = true;
        heroInput.setAttribute("aria-expanded", "false");
        activeIdx = -1;
      };

      const chooseSuggestion = (item) => {
        heroInput.value = item.query || item.label;
        if (heroCat && item.category) {
          const opt = Array.from(heroCat.options).find((o) => o.value === item.category);
          if (opt) heroCat.value = item.category;
        }
        closeSuggestions();
        if (heroForm) heroForm.submit();
      };

      const renderSuggestions = (items) => {
        currentItems = items || [];
        activeIdx = -1;
        if (!currentItems.length) {
          closeSuggestions();
          return;
        }
        heroSuggestions.innerHTML = "";
        currentItems.forEach((item, idx) => {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "search-suggestion-item";
          btn.setAttribute("role", "option");
          btn.setAttribute("aria-selected", "false");
          btn.dataset.index = String(idx);
          btn.innerHTML = `<span>${escapeHtml(item.label)}</span><span class="search-suggestion-kind">${escapeHtml(item.kind)}</span>`;
          btn.addEventListener("mousedown", (ev) => {
            ev.preventDefault();
            chooseSuggestion(item);
          });
          heroSuggestions.appendChild(btn);
        });
        heroSuggestions.hidden = false;
        heroInput.setAttribute("aria-expanded", "true");
      };

      const fetchSuggestions = (q) => {
        fetch(`/api/search/suggestions?q=${encodeURIComponent(q)}`)
          .then((r) => (r.ok ? r.json() : null))
          .then((data) => {
            if (data && Array.isArray(data.suggestions)) {
              renderSuggestions(data.suggestions);
            }
          })
          .catch(() => closeSuggestions());
      };

      heroInput.addEventListener("focus", () => fetchSuggestions(heroInput.value.trim()));
      heroInput.addEventListener("input", () => {
        clearTimeout(debounceTimer);
        const q = heroInput.value.trim();
        debounceTimer = setTimeout(() => fetchSuggestions(q), 140);
      });

      heroInput.addEventListener("keydown", (e) => {
        if (heroSuggestions.hidden || !currentItems.length) return;
        const buttons = heroSuggestions.querySelectorAll(".search-suggestion-item");
        if (e.key === "ArrowDown") {
          e.preventDefault();
          activeIdx = (activeIdx + 1) % currentItems.length;
        } else if (e.key === "ArrowUp") {
          e.preventDefault();
          activeIdx = (activeIdx - 1 + currentItems.length) % currentItems.length;
        } else if (e.key === "Enter" && activeIdx >= 0) {
          e.preventDefault();
          chooseSuggestion(currentItems[activeIdx]);
          return;
        } else if (e.key === "Escape") {
          closeSuggestions();
          return;
        } else {
          return;
        }
        buttons.forEach((b, i) => {
          const isActive = i === activeIdx;
          b.classList.toggle("active", isActive);
          b.setAttribute("aria-selected", isActive ? "true" : "false");
        });
      });

      document.addEventListener("click", (e) => {
        if (!heroInput.contains(e.target) && !heroSuggestions.contains(e.target)) {
          closeSuggestions();
        }
      });
    }

    // 7. Customer registration area autocomplete suggestions (empty until typed)
    const custAreaInput = document.getElementById("cust-area");
    const custAreaBox = document.getElementById("cust-area-suggestions");
    if (custAreaInput && custAreaBox) {
      let areasList = [];
      try {
        areasList = JSON.parse(custAreaInput.dataset.areas || "[]");
      } catch (_) {
        areasList = [];
      }

      const hideAreaSuggestions = () => {
        custAreaBox.hidden = true;
        custAreaInput.setAttribute("aria-expanded", "false");
      };

      const renderAreaSuggestions = (query) => {
        const clean = query.trim().toLowerCase();
        if (!clean) {
          hideAreaSuggestions();
          return;
        }
        const matches = areasList.filter((a) => a.toLowerCase().includes(clean));
        if (!matches.length) {
          hideAreaSuggestions();
          return;
        }
        custAreaBox.innerHTML = "";
        matches.slice(0, 8).forEach((area) => {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "search-suggestion-item";
          btn.setAttribute("role", "option");
          btn.innerHTML = `<span>${escapeHtml(area)}</span><span class="search-suggestion-kind">Area</span>`;
          btn.addEventListener("mousedown", (ev) => {
            ev.preventDefault();
            custAreaInput.value = area;
            custAreaInput.setAttribute("aria-invalid", "false");
            hideAreaSuggestions();
          });
          custAreaBox.appendChild(btn);
        });
        custAreaBox.hidden = false;
        custAreaInput.setAttribute("aria-expanded", "true");
      };

      custAreaInput.addEventListener("input", () => renderAreaSuggestions(custAreaInput.value));
      custAreaInput.addEventListener("blur", () => setTimeout(hideAreaSuggestions, 150));
    }

    // 8. Helper registration: allow empty charge when "Depend on Work" is chosen
    const hChargeType = document.getElementById("h-charge-type");
    const hChargeInput = document.getElementById("h-charge");
    const hChargeReqMark = document.getElementById("h-charge-req-mark");
    if (hChargeType && hChargeInput) {
      const syncChargeReq = () => {
        const depend = hChargeType.value === "depend_on_work";
        hChargeInput.required = !depend;
        if (hChargeReqMark) hChargeReqMark.style.display = depend ? "none" : "inline";
        hChargeInput.placeholder = depend
          ? "Optional — depends on work"
          : "Enter amount in ₹";
      };
      hChargeType.addEventListener("change", syncChargeReq);
      syncChargeReq();
    }

    // 9. Hero personalized greeting
    const greetingEl = document.getElementById("hero-time-greeting");
    if (greetingEl) {
      const uname = (greetingEl.dataset.userName || "").trim();
      greetingEl.innerHTML = uname
        ? `Hello, <span>${escapeHtml(uname)}</span>!`
        : `Welcome to <span>HomeCrew</span>`;
    }

    // 10. Navbar profile avatar dropdown menu
    const userMenuBtn = document.getElementById("user-menu-btn");
    const userMenuDropdown = document.getElementById("user-menu-dropdown");
    if (userMenuBtn && userMenuDropdown) {
      const setOpen = (open) => {
        userMenuDropdown.hidden = !open;
        userMenuBtn.setAttribute("aria-expanded", open ? "true" : "false");
      };
      userMenuBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        setOpen(userMenuDropdown.hidden);
      });
      document.addEventListener("click", (e) => {
        if (!userMenuDropdown.contains(e.target) && !userMenuBtn.contains(e.target)) {
          setOpen(false);
        }
      });
      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") setOpen(false);
      });
    }

    // 11. Auth spotlight carousel highlights
    const authSlideTitle = document.getElementById("auth-slide-title");
    const authSlideDesc = document.getElementById("auth-slide-desc");
    const authDots = document.querySelectorAll(".auth-dot[data-slide]");
    if (authSlideTitle && authSlideDesc && authDots.length) {
      const slides = [
        {
          title: "Trusted pros, delivered fast",
          desc: "Your verified home crew is just one tap away",
        },
        {
          title: "AI problem scan & instant cost",
          desc: "Snap a photo for quick repair estimates & matching helpers",
        },
        {
          title: "Live arrival map & PDF invoices",
          desc: "Track your pro in real time with transparent billing",
        },
      ];
      let idx = 0;
      const showSlide = (i) => {
        idx = i % slides.length;
        authSlideTitle.textContent = slides[idx].title;
        authSlideDesc.textContent = slides[idx].desc;
        authDots.forEach((d, di) => d.classList.toggle("active", di === idx));
      };
      authDots.forEach((dot) => {
        dot.addEventListener("click", () => showSlide(Number(dot.dataset.slide || 0)));
      });
      setInterval(() => showSlide(idx + 1), 4200);
    }
  });
})();

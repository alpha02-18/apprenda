/* ENSET Mohammedia · Plateforme Python — Interactive behaviors */
(function () {
  "use strict";

  function num(value) {
    return Number(value).toLocaleString("fr-FR", { maximumFractionDigits: 1 });
  }

  // ==================== Theme Switch ====================
  function syncThemeSwitch() {
    const isDark = document.documentElement.dataset.theme === "dark";
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.setAttribute("aria-checked", isDark ? "true" : "false");
    });
  }

  window.toggleTheme = function () {
    const root = document.documentElement;
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    try {
      localStorage.setItem("theme", next);
    } catch (e) {}
    syncThemeSwitch();
  };

  // ==================== Accent-insensitive Module Search ====================
  function normalize(str) {
    return (str || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim();
  }

  window.findModules = function (query) {
    const q = normalize(query);
    document.querySelectorAll("[data-search-input]").forEach(function (el) {
      if (el.value !== query) el.value = query;
    });
    const cards = document.querySelectorAll("[data-module]");
    if (!cards.length) return;
    let visible = 0;
    cards.forEach(function (card) {
      const hay = normalize(card.getAttribute("data-module") || card.textContent);
      const show = !q || hay.includes(q);
      card.hidden = !show;
      if (show) visible += 1;
    });
    const empty = document.getElementById("modules-empty");
    if (empty) empty.hidden = visible > 0;
  };

  // ==================== Popovers & Modals ====================
  function closePopovers(except) {
    document.querySelectorAll("[data-popover]").forEach(function (pop) {
      if (pop !== except) {
        pop.hidden = true;
        const trigger = document.querySelector('[aria-controls="' + pop.id + '"]');
        if (trigger) trigger.setAttribute("aria-expanded", "false");
      }
    });
  }

  let lastFocus = null;
  let confirmAction = null;

  function focusables(modal) {
    return Array.from(
      modal.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex="0"]')
    ).filter(function (node) { return node.offsetParent !== null; });
  }

  function openModal(modal) {
    lastFocus = document.activeElement;
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    const first = focusables(modal)[0];
    if (first) first.focus();
  }

  function closeModals() {
    let wasOpen = false;
    document.querySelectorAll("[data-modal]").forEach(function (m) {
      if (!m.hidden) wasOpen = true;
      m.hidden = true;
    });
    document.body.style.overflow = "";
    confirmAction = null;
    if (wasOpen && lastFocus && document.contains(lastFocus)) lastFocus.focus();
    lastFocus = null;
  }

  function closeMobileNav() {
    const nav = document.getElementById("mobile-nav");
    const btn = document.querySelector("[data-mobile-toggle]");
    if (nav) nav.hidden = true;
    if (btn) btn.setAttribute("aria-expanded", "false");
  }

  function askConfirm(message, danger, action) {
    const modal = document.getElementById("modal-confirm");
    const text = document.getElementById("confirm-text");
    const ok = document.getElementById("confirm-ok");
    if (!modal || !text || !ok) {
      if (window.confirm(message)) action();
      return;
    }
    text.textContent = message;
    ok.classList.toggle("btn-danger", danger);
    openModal(modal);
    confirmAction = action;
  }

  function initUploads() {
    document.querySelectorAll("[data-upload]").forEach(function (box) {
      const form = box.closest("form");
      const input = box.querySelector('input[type="file"]');
      const list = box.querySelector(".upload-list");
      const errorEl = box.querySelector(".upload-error");
      const maxFiles = Number(box.dataset.maxFiles);
      const maxSize = Number(box.dataset.maxSize);
      const maxTotal = Number(box.dataset.maxTotal);
      const allowed = input.accept.split(",");
      let files = [];
      let urls = [];

      function sizeLabel(size) {
        return size < 1048576 ? Math.max(1, Math.round(size / 1024)) + " Ko" : num(size / 1048576) + " Mo";
      }

      function sync() {
        const data = new DataTransfer();
        files.forEach(function (f) { data.items.add(f); });
        input.files = data.files;
        urls.forEach(function (u) { URL.revokeObjectURL(u); });
        urls = [];
        list.textContent = "";
        files.forEach(function (f, index) {
          const item = document.createElement("li");
          item.className = "upload-item";
          if (f.type.indexOf("image/") === 0) {
            const img = document.createElement("img");
            const url = URL.createObjectURL(f);
            urls.push(url);
            img.src = url;
            img.alt = "";
            item.appendChild(img);
          } else {
            const ext = document.createElement("span");
            ext.className = "file-ext";
            ext.textContent = f.name.split(".").pop();
            item.appendChild(ext);
          }
          const text = document.createElement("span");
          const name = document.createElement("strong");
          const size = document.createElement("small");
          name.textContent = f.name;
          size.textContent = sizeLabel(f.size);
          text.append(name, size);
          const remove = document.createElement("button");
          remove.type = "button";
          remove.className = "icon-btn";
          remove.setAttribute("aria-label", "Retirer " + f.name);
          remove.textContent = "✕";
          remove.addEventListener("click", function () {
            files.splice(index, 1);
            showError("");
            sync();
            input.focus();
          });
          item.append(text, remove);
          list.appendChild(item);
        });
      }

      function showError(text) {
        errorEl.textContent = text;
        errorEl.hidden = !text;
      }

      function add(incoming) {
        let error = "";
        Array.from(incoming).forEach(function (f) {
          const ext = "." + f.name.split(".").pop().toLowerCase();
          const total = files.reduce(function (sum, x) { return sum + x.size; }, 0);
          const known = files.some(function (x) { return x.name === f.name && x.size === f.size && x.lastModified === f.lastModified; });
          if (known) return;
          if (allowed.indexOf(ext) === -1) error = "Type de fichier non accepté : " + f.name;
          else if (!f.size) error = "Le fichier " + f.name + " est vide.";
          else if (f.size > maxSize) error = f.name + " dépasse " + sizeLabel(maxSize) + ".";
          else if (files.length >= maxFiles) error = "Vous pouvez joindre " + maxFiles + " fichiers au maximum.";
          else if (total + f.size > maxTotal) error = "Les pièces jointes dépassent " + sizeLabel(maxTotal) + " au total.";
          else files.push(f);
        });
        showError(error);
        sync();
      }

      input.addEventListener("change", function () { add(input.files); });
      form.addEventListener("paste", function (ev) {
        if (ev.clipboardData && ev.clipboardData.files.length) {
          ev.preventDefault();
          add(ev.clipboardData.files);
        }
      });
      form.addEventListener("dragover", function (ev) {
        if (Array.from(ev.dataTransfer.types).indexOf("Files") !== -1) ev.preventDefault();
      });
      form.addEventListener("drop", function (ev) {
        if (ev.dataTransfer.files.length) {
          ev.preventDefault();
          add(ev.dataTransfer.files);
        }
      });
    });
  }

  function initCompose() {
    const form = document.getElementById("compose-form");
    if (!form || !form.elements.mode) return;
    const search = document.getElementById("people-search");
    const counter = document.getElementById("people-count");
    const people = Array.from(form.querySelectorAll("[data-person]"));

    function update() {
      const mode = form.elements.mode.value;
      form.querySelectorAll("[data-mode]").forEach(function (box) { box.hidden = box.dataset.mode !== mode; });
      form.elements.group.required = mode === "group";
      const checked = form.querySelectorAll('input[name="to"]:checked').length;
      counter.textContent = checked === 0 ? "Aucune personne choisie" : checked + (checked === 1 ? " personne choisie" : " personnes choisies");
      let count = checked;
      if (mode === "all") count = people.length;
      if (mode === "group") count = Number(form.elements.group.selectedOptions[0].dataset.count || 0);
      const boxes = form.querySelectorAll('input[name="to"]');
      if (boxes[0]) boxes[0].setCustomValidity(mode === "people" && !checked ? "Choisissez au moins un destinataire." : "");
      if (count > 1) form.setAttribute("data-confirm", "Envoyer ce message à " + count + " apprenants ?");
      else form.removeAttribute("data-confirm");
    }

    search.addEventListener("input", function () {
      const needle = normalize(search.value);
      people.forEach(function (row) { row.hidden = normalize(row.dataset.person).indexOf(needle) === -1; });
    });
    search.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") ev.preventDefault();
    });
    form.addEventListener("invalid", function (ev) {
      if (ev.target.name !== "to") return;
      search.value = "";
      people.forEach(function (row) { row.hidden = false; });
    }, true);
    form.addEventListener("change", update);
    update();
  }

  function initForms() {
    const okBtn = document.getElementById("confirm-ok");
    if (okBtn) {
      okBtn.addEventListener("click", function () {
        const action = confirmAction;
        closeModals();
        if (action) action();
      });
    }

    document.addEventListener("submit", function (ev) {
      const form = ev.target;
      const submitter = ev.submitter;
      if (form.dataset.busy === "1") {
        ev.preventDefault();
        return;
      }

      let message = form.getAttribute("data-confirm");
      if (form.id === "quiz-form" && submitter && submitter.value === "finish") {
        const missing =
          form.querySelectorAll(".question-card").length -
          form.querySelectorAll('input[type="radio"]:checked').length;
        if (missing > 0) {
          message =
            (missing === 1 ? "Il reste 1 question sans réponse. " : "Il reste " + missing + " questions sans réponse. ") +
            "Terminer quand même ? Cette tentative sera comptabilisée.";
        }
      }

      if (message && form.dataset.confirmed !== "1") {
        ev.preventDefault();
        askConfirm(message, form.hasAttribute("data-confirm-danger"), function () {
          form.dataset.confirmed = "1";
          form.requestSubmit(submitter || undefined);
        });
        return;
      }

      form.dataset.busy = "1";
      setTimeout(function () {
        form.querySelectorAll('button[type="submit"]').forEach(function (b) { b.disabled = true; });
      }, 0);
    });

    window.addEventListener("pageshow", function () {
      document.querySelectorAll("form[data-busy]").forEach(function (form) {
        delete form.dataset.busy;
        delete form.dataset.confirmed;
        form.querySelectorAll('button[type="submit"]').forEach(function (b) { b.disabled = false; });
      });
    });
  }

  document.addEventListener("click", function (ev) {
    const themeBtn = ev.target.closest("[data-theme-toggle]");
    if (themeBtn) {
      ev.preventDefault();
      window.toggleTheme();
      return;
    }

    const popTrigger = ev.target.closest("[data-popover-toggle]");
    if (popTrigger) {
      ev.preventDefault();
      const targetId = popTrigger.getAttribute("data-popover-toggle");
      const pop = document.getElementById(targetId);
      if (!pop) return;
      const opening = pop.hidden;
      closePopovers(pop);
      closeMobileNav();
      pop.hidden = !opening;
      popTrigger.setAttribute("aria-expanded", opening ? "true" : "false");
      return;
    }

    const modalTrigger = ev.target.closest("[data-modal-open]");
    if (modalTrigger) {
      ev.preventDefault();
      closePopovers();
      const targetId = modalTrigger.getAttribute("data-modal-open");
      const modal = document.getElementById(targetId);
      if (modal) openModal(modal);
      return;
    }

    const detailTrigger = ev.target.closest("[data-user-detail]");
    if (detailTrigger) {
      ev.preventDefault();
      closePopovers();
      const url = detailTrigger.getAttribute("data-user-detail");
      if (url) openUserDetailModal(url);
      return;
    }

    const editTrigger = ev.target.closest("[data-edit-user]");
    if (editTrigger) {
      ev.preventDefault();
      closePopovers();
      const modal = document.getElementById("modal-edit-user");
      const form = document.getElementById("edit-user-form");
      const nameInput = document.getElementById("edit-user-name");
      const emailInput = document.getElementById("edit-user-email");
      if (modal && form && nameInput && emailInput) {
        form.action = editTrigger.getAttribute("data-edit-user") || "";
        nameInput.value = editTrigger.getAttribute("data-user-name") || "";
        emailInput.value = editTrigger.getAttribute("data-user-email") || "";
        openModal(modal);
      }
      return;
    }

    const modalClose = ev.target.closest("[data-modal-close]");
    if (modalClose) {
      ev.preventDefault();
      closeModals();
      return;
    }

    if (ev.target.matches("[data-modal]")) {
      closeModals();
      return;
    }

    const mobileTrigger = ev.target.closest("[data-mobile-toggle]");
    if (mobileTrigger) {
      closePopovers();
      const nav = document.getElementById("mobile-nav");
      if (nav) {
        const opening = nav.hidden;
        nav.hidden = !opening;
        mobileTrigger.setAttribute("aria-expanded", opening ? "true" : "false");
      }
      return;
    }

    const mobileLink = ev.target.closest("#mobile-nav a");
    if (mobileLink) closeMobileNav();

    if (!ev.target.closest(".popover-wrap")) {
      closePopovers();
    }
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") {
      closePopovers();
      closeModals();
      closeMobileNav();
      return;
    }
    if (ev.key !== "Tab") return;
    const modal = document.querySelector("[data-modal]:not([hidden])");
    if (!modal) return;
    const items = focusables(modal);
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (ev.shiftKey && document.activeElement === first) {
      ev.preventDefault();
      last.focus();
    } else if (!ev.shiftKey && document.activeElement === last) {
      ev.preventDefault();
      first.focus();
    }
  });

  // Search Enter key: scroll to #modules or redirect to base#modules
  document.querySelectorAll("[data-search-input]").forEach(function (input) {
    input.addEventListener("input", function () { window.findModules(input.value); });
    input.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter") return;
      const section = document.getElementById("modules");
      if (section) {
        ev.preventDefault();
        window.findModules(input.value);
        closeMobileNav();
        section.scrollIntoView({ block: "start" });
      } else {
        ev.preventDefault();
        const base = input.getAttribute("data-search-base") || "/";
        try { sessionStorage.setItem("module-search", input.value); } catch (e) {}
        window.location.href = base + "#modules";
      }
    });
  });

  function restoreSearch() {
    if (!document.getElementById("modules")) return;
    let saved = null;
    try {
      saved = sessionStorage.getItem("module-search");
      sessionStorage.removeItem("module-search");
    } catch (e) {}
    if (saved) window.findModules(saved);
  }

  // ==================== Certificate Live Preview ====================
  function initCertificatePreview() {
    const nameInput = document.getElementById("cert-name");
    const dateInput = document.getElementById("cert-date");
    const trackSelect = document.getElementById("cert-track");
    const previewWell = document.getElementById("cert-preview-well");
    const certPaper = document.getElementById("cert-paper");
    const previewName = document.getElementById("cert-preview-name");
    const previewDate = document.getElementById("cert-preview-date");
    const previewTrack = document.getElementById("cert-preview-track");
    const previewDesc = document.getElementById("cert-preview-desc");
    const previewId = document.getElementById("cert-preview-id");
    const previewFoot = document.getElementById("cert-preview-foot");
    const watermark = document.getElementById("cert-watermark");
    const lockOverlay = document.getElementById("cert-lock-overlay");
    const lockReasonEl = document.getElementById("cert-lock-reason");
    const downloadBtn = document.getElementById("cert-download-btn");
    const btnLabel = document.getElementById("cert-btn-label");
    const iconDl = document.getElementById("cert-btn-icon-dl");
    const iconLock = document.getElementById("cert-btn-icon-lock");
    const iconGo = document.getElementById("cert-btn-icon-go");
    const noteEl = document.getElementById("cert-status-note");

    if (!nameInput || !previewName) return;

    const isAuth = Boolean(downloadBtn && downloadBtn.dataset.authenticated === "1");
    const anyUnlocked = Boolean(previewWell && previewWell.dataset.anyUnlocked === "1");

    function setHidden(el, hide) {
      if (!el) return;
      if (hide) el.setAttribute("hidden", "");
      else el.removeAttribute("hidden");
    }

    function update() {
      if (!trackSelect) return;
      const opt = trackSelect.options[trackSelect.selectedIndex];
      if (!opt) return;

      const href = opt.dataset.href || "";
      const locked = opt.dataset.locked === "1";

      if (dateInput && dateInput.readOnly && opt.dataset.date) {
        dateInput.value = opt.dataset.date;
      }
      if (previewTrack) previewTrack.textContent = opt.dataset.subtitle || opt.text;
      if (previewDesc) {
        previewDesc.textContent =
          opt.dataset.desc ||
          "Pour avoir validé avec succès l'ensemble des modules de la formation Python à l'ENSET Mohammedia.";
      }
      if (previewId) {
        previewId.textContent = opt.dataset.certId || "APERÇU · IDENTIFIANT ATTRIBUÉ À LA RÉUSSITE";
      }

      if (previewWell) previewWell.classList.toggle("is-locked", locked);
      if (certPaper) certPaper.classList.toggle("is-locked", locked);
      setHidden(watermark, !locked);
      setHidden(lockOverlay, !locked);
      if (previewFoot) setHidden(previewFoot, locked);

      if (locked) {
        previewName.textContent = "•••••••• ••••••••";
        if (previewDate) previewDate.textContent = "NON DÉLIVRÉ";
        if (lockReasonEl && opt.dataset.lockReason) {
          lockReasonEl.textContent = opt.dataset.lockReason;
        }
      } else if (anyUnlocked) {
        const realName = (previewWell && previewWell.dataset.realName) || nameInput.value.trim().toUpperCase() || "VOTRE NOM";
        previewName.textContent = realName;
        if (previewDate) previewDate.textContent = opt.dataset.date || (dateInput ? dateInput.value.trim() : "—");
      }

      if (downloadBtn) {
        const fallbackLabel = isAuth ? "Télécharger votre certificat" : "Commencer le cours pour avoir votre certificat";
        if (btnLabel) btnLabel.textContent = opt.dataset.button || fallbackLabel;
        if (noteEl && opt.dataset.note) noteEl.textContent = opt.dataset.note;

        if (!locked && href) {
          downloadBtn.setAttribute("href", href);
          downloadBtn.setAttribute("aria-disabled", "false");
          downloadBtn.removeAttribute("tabindex");
          downloadBtn.classList.remove("is-locked");
          setHidden(iconDl, false);
          setHidden(iconLock, true);
          setHidden(iconGo, true);
        } else if (isAuth) {
          downloadBtn.removeAttribute("href");
          downloadBtn.setAttribute("aria-disabled", "true");
          downloadBtn.setAttribute("tabindex", "-1");
          downloadBtn.classList.add("is-locked");
          setHidden(iconDl, true);
          setHidden(iconLock, false);
          setHidden(iconGo, true);
        } else {
          downloadBtn.setAttribute("href", href || "/app");
          downloadBtn.setAttribute("aria-disabled", "false");
          downloadBtn.removeAttribute("tabindex");
          downloadBtn.classList.remove("is-locked");
          setHidden(iconDl, true);
          setHidden(iconLock, true);
          setHidden(iconGo, false);
        }
      }
    }

    if (downloadBtn) {
      downloadBtn.addEventListener("click", function (ev) {
        if (downloadBtn.getAttribute("aria-disabled") === "true") {
          ev.preventDefault();
        }
      });
      downloadBtn.addEventListener("contextmenu", function (ev) {
        if (downloadBtn.getAttribute("aria-disabled") === "true") {
          ev.preventDefault();
        }
      });
    }

    if (certPaper) {
      certPaper.addEventListener("contextmenu", function (ev) {
        if (certPaper.classList.contains("is-locked")) ev.preventDefault();
      });
      certPaper.addEventListener("dragstart", function (ev) {
        if (certPaper.classList.contains("is-locked")) ev.preventDefault();
      });
    }

    if (trackSelect) trackSelect.addEventListener("change", update);
    update();
  }

  // ==================== Scroll Spy Active Nav Link ====================
  function initScrollSpy() {
    const sections = ["programme", "modules", "certificat"]
      .map(function (id) { return document.getElementById(id); })
      .filter(Boolean);
    if (!sections.length || !("IntersectionObserver" in window)) return;

    const links = document.querySelectorAll('.nav-links a[href*="#"]');
    function setActive(id) {
      links.forEach(function (link) {
        const href = link.getAttribute("href") || "";
        const match = href.endsWith("#" + id);
        if (href.includes("#programme") || href.includes("#modules") || href.includes("#certificat")) {
          link.classList.toggle("active", match);
        }
      });
    }

    const observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) setActive(entry.target.id);
        });
      },
      { rootMargin: "-25% 0px -60% 0px", threshold: 0.05 }
    );
    sections.forEach(function (s) { observer.observe(s); });
  }

  // ==================== Quiz Live Counter ====================
  function initQuizCounter() {
    const counter = document.getElementById("quiz-counter");
    const form = document.getElementById("quiz-form");
    if (!counter || !form) return;
    const total = Number(counter.getAttribute("data-total") || 0);
    const meter = document.getElementById("quiz-meter");
    let dirty = false;
    function update() {
      const answered = form.querySelectorAll('input[type="radio"]:checked').length;
      counter.textContent = answered + " / " + total + " questions répondues";
      if (meter && total) meter.style.width = Math.round((100 * answered) / total) + "%";
    }
    form.addEventListener("change", function () {
      dirty = true;
      update();
    });
    window.addEventListener("beforeunload", function (ev) {
      if (dirty && form.dataset.busy !== "1") ev.preventDefault();
    });
    update();
  }

  // ==================== Hero IDE Animation ====================
  function initCodeWindowAnimation() {
    const win = document.getElementById("hero-code-window");
    const codeEl = document.getElementById("hero-code-content");
    const termEl = document.getElementById("hero-term-content");
    const statusEl = document.getElementById("hero-code-status");
    const statusText = statusEl ? statusEl.querySelector(".code-status-text") : null;
    if (!win || !codeEl || !termEl) return;

    if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    const lines = [
      [{ cls: "tok-c", text: "# Formation Python - ENSET Mohammedia" }],
      [],
      [
        { cls: "tok-k", text: "def " },
        { cls: "tok-f", text: "bienvenue" },
        { cls: "tok-p", text: "(nom):" },
      ],
      [
        { cls: "", text: "    " },
        { cls: "tok-b", text: "print" },
        { cls: "tok-p", text: "(" },
        { cls: "tok-s", text: 'f"Bonjour ' },
        { cls: "tok-p", text: "{nom}" },
        { cls: "tok-s", text: ' !"' },
        { cls: "tok-p", text: ")" },
      ],
      [
        { cls: "", text: "    " },
        { cls: "tok-b", text: "print" },
        { cls: "tok-p", text: "(" },
        { cls: "tok-s", text: '"Bienvenue dans votre formation Python."' },
        { cls: "tok-p", text: ")" },
      ],
      [],
      [
        { cls: "tok-f", text: "bienvenue" },
        { cls: "tok-p", text: "(" },
        { cls: "tok-s", text: '"Étudiant ENSET"' },
        { cls: "tok-p", text: ")" },
      ],
    ];

    const cmdText = "python main.py";
    const outLines = [
      "> Bonjour Étudiant ENSET !",
      "> Bienvenue dans votre formation Python.",
    ];

    let timer = null;
    let isVisible = true;
    let isRunning = false;
    let hasFinished = false;
    let runToken = 0;

    function setStatus(state, label) {
      if (!statusEl) return;
      statusEl.classList.remove("is-typing", "is-running", "is-done");
      if (state) statusEl.classList.add(state);
      if (statusText) statusText.textContent = label;
    }

    function clearTimer() {
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
    }

    function wait(ms, token, fn) {
      clearTimer();
      timer = setTimeout(function () {
        timer = null;
        if (token !== runToken) return;
        if (document.hidden || !isVisible) {
          isRunning = false;
          return;
        }
        fn();
      }, ms);
    }

    function makeCaret(cls) {
      const caret = document.createElement("span");
      caret.className = cls;
      caret.setAttribute("aria-hidden", "true");
      return caret;
    }

    function renderIdleTerminal(withCaret) {
      termEl.textContent = "";
      const prompt = document.createElement("span");
      prompt.className = "term-prompt";
      prompt.textContent = "$ ";
      termEl.appendChild(prompt);
      if (withCaret) termEl.appendChild(makeCaret("term-caret"));
    }

    function startCycle() {
      runToken += 1;
      const token = runToken;
      isRunning = true;

      codeEl.textContent = "";
      renderIdleTerminal(false);
      setStatus("is-typing", "Édition...");

      let lineIdx = 0;
      let tokIdx = 0;
      let charIdx = 0;
      let curSpan = null;
      const caret = makeCaret("code-caret");
      codeEl.appendChild(caret);

      function stepCode() {
        if (lineIdx >= lines.length) {
          wait(380, token, function () {
            caret.remove();
            stepCommand(0);
          });
          return;
        }

        const toks = lines[lineIdx];
        if (!toks.length) {
          codeEl.insertBefore(document.createTextNode("\n"), caret);
          lineIdx += 1;
          tokIdx = 0;
          charIdx = 0;
          curSpan = null;
          wait(90, token, stepCode);
          return;
        }

        const tok = toks[tokIdx];
        if (!curSpan) {
          if (tok.cls) {
            curSpan = document.createElement("span");
            curSpan.className = tok.cls;
            codeEl.insertBefore(curSpan, caret);
          } else {
            curSpan = document.createTextNode("");
            codeEl.insertBefore(curSpan, caret);
          }
        }

        const ch = tok.text.charAt(charIdx);
        if (curSpan.nodeType === 3) {
          curSpan.nodeValue += ch;
        } else {
          curSpan.textContent += ch;
        }
        charIdx += 1;

        if (charIdx >= tok.text.length) {
          tokIdx += 1;
          charIdx = 0;
          curSpan = null;
          if (tokIdx >= toks.length) {
            lineIdx += 1;
            tokIdx = 0;
            if (lineIdx < lines.length) {
              codeEl.insertBefore(document.createTextNode("\n"), caret);
            }
            wait(110, token, stepCode);
            return;
          }
        }

        wait(ch === " " ? 14 : 24, token, stepCode);
      }

      function stepCommand(idx) {
        if (idx === 0) {
          setStatus("is-running", "Exécution...");
          termEl.textContent = "";
          const prompt = document.createElement("span");
          prompt.className = "term-prompt";
          prompt.textContent = "$ ";
          termEl.appendChild(prompt);
          termEl.appendChild(makeCaret("term-caret"));
        }
        const prompt = termEl.querySelector(".term-prompt");
        if (idx < cmdText.length) {
          prompt.textContent += cmdText.charAt(idx);
          wait(38, token, function () { stepCommand(idx + 1); });
          return;
        }
        wait(280, token, function () { stepOutput(0); });
      }

      function stepOutput(idx) {
        const oldCaret = termEl.querySelector(".term-caret");
        if (oldCaret) oldCaret.remove();

        if (idx < outLines.length) {
          termEl.appendChild(document.createTextNode("\n"));
          const line = document.createElement("span");
          line.className = "term-out term-line-enter";
          line.textContent = outLines[idx];
          termEl.appendChild(line);
          wait(idx === 0 ? 240 : 180, token, function () { stepOutput(idx + 1); });
          return;
        }

        setStatus("is-done", "Terminé ✓");
        termEl.appendChild(document.createTextNode("\n"));
        const idlePrompt = document.createElement("span");
        idlePrompt.className = "term-prompt";
        idlePrompt.textContent = "$ ";
        termEl.appendChild(idlePrompt);
        isRunning = false;
        hasFinished = true;
      }

      wait(260, token, stepCode);
    }

    function maybeResume() {
      if (!document.hidden && isVisible && !isRunning && !hasFinished) {
        startCycle();
      }
    }

    document.addEventListener("visibilitychange", function () {
      if (document.hidden) {
        clearTimer();
        isRunning = false;
      } else {
        maybeResume();
      }
    });

    if ("IntersectionObserver" in window) {
      const obs = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            isVisible = entry.isIntersecting;
            if (!isVisible) {
              clearTimer();
              isRunning = false;
            } else {
              maybeResume();
            }
          });
        },
        { threshold: 0.1 }
      );
      obs.observe(win);
    }

    startCycle();
  }

  // ==================== Admin Performance Area Chart ====================
  function initAdminCharts() {
    const card = document.getElementById("admin-perf-chart");
    const svg = document.getElementById("admin-perf-svg");
    if (!card || !svg) return;

    let timeline;
    try {
      timeline = JSON.parse(card.getAttribute("data-timeline") || "{}");
    } catch (e) {
      return;
    }

    const subtitleEl = document.getElementById("admin-chart-subtitle");
    const tabs = card.querySelectorAll(".admin-period-btn");
    const ns = "http://www.w3.org/2000/svg";

    function el(tag, attrs, text) {
      const node = document.createElementNS(ns, tag);
      if (attrs) {
        Object.keys(attrs).forEach(function (k) {
          node.setAttribute(k, String(attrs[k]));
        });
      }
      if (text !== undefined) node.textContent = text;
      return node;
    }

    let currentPeriod = "6m";

    function render(periodKey) {
      currentPeriod = periodKey;
      const series = timeline[periodKey] || timeline["6m"];
      if (!series || !series.points || !series.points.length) return;
      if (subtitleEl && series.subtitle) subtitleEl.textContent = series.subtitle;

      const pts = series.points;
      const W = Math.max(260, Math.round(svg.getBoundingClientRect().width) || 600), H = 220;
      svg.setAttribute("viewBox", "0 0 " + W + " " + H);
      const padL = 44, padR = 26, padT = 26, padB = 30;
      const plotW = W - padL - padR;
      const plotH = H - padT - padB;

      while (svg.firstChild) svg.removeChild(svg.firstChild);

      const defs = el("defs");
      const grad = el("linearGradient", { id: "adminAreaGrad", x1: "0", y1: "0", x2: "0", y2: "1" });
      grad.appendChild(el("stop", { offset: "0%", "stop-color": "#3b82f6", "stop-opacity": "0.34" }));
      grad.appendChild(el("stop", { offset: "100%", "stop-color": "#3b82f6", "stop-opacity": "0.0" }));
      defs.appendChild(grad);
      svg.appendChild(defs);

      // Horizontal grid lines + Y-axis labels
      [0, 25, 50, 75, 100].forEach(function (v) {
        const y = padT + plotH * (1 - v / 100);
        svg.appendChild(el("line", {
          x1: padL, y1: y, x2: W - padR, y2: y,
          class: "admin-chart-grid",
        }));
        svg.appendChild(el("text", {
          x: padL - 10, y: y + 4,
          "text-anchor": "end",
          class: "admin-chart-axis",
        }, v + " %"));
      });

      const coords = pts.map(function (p, i) {
        const ratio = pts.length > 1 ? i / (pts.length - 1) : 0.5;
        const hasValue = p.value !== null && p.value !== undefined;
        const val = Math.max(0, Math.min(100, Number(p.value) || 0));
        return {
          x: padL + ratio * plotW,
          y: padT + plotH * (1 - val / 100),
          label: p.label || "",
          value: val,
          hasValue: hasValue,
        };
      });

      const labelStep = Math.max(1, Math.ceil(40 / (plotW / Math.max(1, coords.length - 1))));
      coords.forEach(function (c, idx) {
        if ((coords.length - 1 - idx) % labelStep !== 0) return;
        svg.appendChild(el("text", {
          x: c.x, y: H - 8,
          "text-anchor": "middle",
          class: "admin-chart-axis",
        }, c.label));
      });

      const known = coords.filter(function (c) { return c.hasValue; });
      if (!known.length) {
        svg.appendChild(el("text", {
          x: padL + plotW / 2, y: padT + plotH / 2,
          "text-anchor": "middle",
          class: "admin-chart-axis",
        }, "Aucun résultat sur cette période"));
        return;
      }

      // Smooth cubic bezier path
      let lineD = "M " + known[0].x.toFixed(1) + " " + known[0].y.toFixed(1);
      for (let i = 0; i < known.length - 1; i++) {
        const p0 = known[i];
        const p1 = known[i + 1];
        const cx = ((p0.x + p1.x) / 2).toFixed(1);
        lineD += " C " + cx + " " + p0.y.toFixed(1) + ", " + cx + " " + p1.y.toFixed(1) + ", " + p1.x.toFixed(1) + " " + p1.y.toFixed(1);
      }

      const last = known[known.length - 1];
      const baseY = (padT + plotH).toFixed(1);
      const areaD = lineD + " L " + last.x.toFixed(1) + " " + baseY + " L " + known[0].x.toFixed(1) + " " + baseY + " Z";

      svg.appendChild(el("path", { d: areaD, fill: "url(#adminAreaGrad)" }));
      svg.appendChild(el("path", { d: lineD, fill: "none", stroke: "#3b82f6", "stroke-width": "2.6", "stroke-linecap": "round" }));

      // Points
      known.forEach(function (c, idx) {
        const isLast = idx === known.length - 1;
        if (isLast) {
          svg.appendChild(el("circle", { cx: c.x, cy: c.y, r: "8", fill: "#3b82f6", opacity: "0.22" }));
        }
        svg.appendChild(el("circle", {
          cx: c.x, cy: c.y, r: isLast ? "4.5" : "3.5",
          fill: "#60a5fa", stroke: "#1d4ed8", "stroke-width": "1.5",
        }));
      });

      // Floating pill badge above last data point
      const pillText = num(last.value) + " %";
      const pillW = Math.max(46, pillText.length * 7.5 + 16);
      const pillH = 22;
      const pillX = Math.min(W - pillW - 4, Math.max(padL, last.x - pillW / 2));
      const pillY = Math.max(4, last.y - pillH - 11);
      svg.appendChild(el("rect", {
        x: pillX, y: pillY, width: pillW, height: pillH, rx: "7",
        class: "admin-chart-pill-bg",
      }));
      svg.appendChild(el("text", {
        x: pillX + pillW / 2, y: pillY + 14.5,
        "text-anchor": "middle",
        class: "admin-chart-pill-text",
      }, pillText));
    }

    tabs.forEach(function (btn) {
      btn.addEventListener("click", function () {
        tabs.forEach(function (b) {
          const active = b === btn;
          b.classList.toggle("active", active);
          b.setAttribute("aria-pressed", active ? "true" : "false");
        });
        render(btn.getAttribute("data-period") || "6m");
      });
    });

    render("6m");
    if ("ResizeObserver" in window) {
      let lastWidth = svg.getBoundingClientRect().width;
      new ResizeObserver(function () {
        const width = svg.getBoundingClientRect().width;
        if (Math.abs(width - lastWidth) < 1) return;
        lastWidth = width;
        render(currentPeriod);
      }).observe(svg);
    }
  }

  // ==================== User Details Modal ====================
  function escHtml(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  let detailRequest = 0;

  function openUserDetailModal(url) {
    const modal = document.getElementById("modal-user-detail");
    const titleEl = document.getElementById("title-user-detail");
    const subEl = document.getElementById("user-detail-sub");
    const bodyEl = document.getElementById("user-detail-body");
    const spaceBtn = document.getElementById("user-detail-space");
    const csvBtn = document.getElementById("user-detail-csv");
    if (!modal || !bodyEl) return;

    if (titleEl) titleEl.textContent = "Détails de l'apprenant";
    if (subEl) subEl.textContent = "";
    bodyEl.innerHTML = '<p style="margin:0;color:var(--mute)">Chargement des informations...</p>';
    if (spaceBtn) spaceBtn.hidden = true;
    if (csvBtn) csvBtn.hidden = true;

    openModal(modal);
    detailRequest += 1;
    const request = detailRequest;

    fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (d) {
        if (request !== detailRequest) return;
        const statusCls =
          d.status_key === "validated" ? "badge-ok" :
          d.status_key === "in_progress" ? "badge-bases" :
          d.status_key === "failed" ? "badge-err" : "badge-neutral";

        if (titleEl) {
          titleEl.innerHTML =
            escHtml(d.name) +
            ' <span class="badge ' + statusCls + '" style="margin-left:8px;vertical-align:middle">' +
            escHtml(d.status_label) + "</span>";
        }
        if (subEl) subEl.textContent = d.email || "";

        if (spaceBtn && d.viewer_is_admin && d.space_href) {
          spaceBtn.href = d.space_href;
          spaceBtn.hidden = false;
        }
        if (csvBtn && d.csv_href) {
          csvBtn.href = d.csv_href;
          csvBtn.hidden = false;
        }

        const avgStr = d.avg_score !== null && d.avg_score !== undefined ? num(d.avg_score) + " %" : "—";
        const certsTotal = (d.final_cert ? 1 : 0) + (d.module_certs_count || 0);

        let html =
          '<div class="detail-kpis">' +
            '<div class="detail-kpi"><small>Progression</small><strong>' + escHtml(d.progress_pct) + ' %</strong><span>' + escHtml(d.passed_count) + '/' + escHtml(d.total_modules) + ' modules</span></div>' +
            '<div class="detail-kpi"><small>Score moyen</small><strong>' + escHtml(avgStr) + '</strong><span>' + escHtml(d.completed_attempts) + ' terminés</span></div>' +
            '<div class="detail-kpi"><small>Tentatives</small><strong>' + escHtml(d.total_attempts) + '</strong><span>au total</span></div>' +
            '<div class="detail-kpi"><small>Certificats</small><strong>' + escHtml(certsTotal) + '</strong><span>' + (d.final_cert ? 'Certificat final' : 'En cours') + '</span></div>' +
          '</div>';

        if (d.final_cert) {
          html +=
            '<div class="detail-cert-banner">' +
              '<div><strong>Certificat final délivré</strong><small>' + escHtml(d.final_cert.id) + (d.final_cert.date ? ' · ' + escHtml(d.final_cert.date) : '') + '</small></div>' +
              '<a class="btn btn-sm" href="' + escHtml(d.final_cert.href) + '">Télécharger PDF</a>' +
            '</div>';
        }

        // Modules
        html += '<div class="detail-section"><h4>Modules</h4><div class="detail-mod-grid">';
        (d.modules || []).forEach(function (m) {
          const scoreLabel = m.best_score !== null && m.best_score !== undefined ? "Meilleur : " + num(m.best_score) + " %" : "Aucune note";
          html +=
            '<div class="detail-mod-item">' +
              '<div class="detail-mod-top"><strong>' + escHtml(m.title) + '</strong><span class="badge badge-' + escHtml(m.badge) + '">' + escHtml(m.state) + '</span></div>' +
              '<div class="detail-mod-meta"><span>' + escHtml(scoreLabel) + ' · ' + escHtml(m.attempts) + ' tentative(s)</span>' +
              (m.cert_href ? '<a class="detail-link" href="' + escHtml(m.cert_href) + '">Attestation PDF</a>' : '') +
              '</div>' +
            '</div>';
        });
        html += '</div></div>';

        // Skills
        if (d.skills && d.skills.length) {
          html += '<div class="detail-section"><h4>Maîtrise des compétences</h4>';
          d.skills.forEach(function (sk) {
            const skCls = sk.label === "Acquise" ? "badge-ok" : sk.label === "À consolider" ? "badge-warn" : "badge-err";
            html +=
              '<div class="skill-row">' +
                '<div class="skill-head">' +
                  '<strong>' + escHtml(sk.name) + ' <span class="badge ' + skCls + '" style="margin-left:6px">' + escHtml(sk.label) + '</span></strong>' +
                  '<small>' + escHtml(sk.got) + '/' + escHtml(sk.total) + ' pts · ' + escHtml(sk.pct) + ' %</small>' +
                '</div>' +
                '<div class="meter"><i style="width:' + escHtml(sk.pct) + '%"></i></div>' +
              '</div>';
          });
          html += '</div>';
        }

        // Attempts history
        html += '<div class="detail-section"><h4>Historique des tentatives</h4>';
        if (d.attempts && d.attempts.length) {
          html += '<div class="detail-attempts">';
          d.attempts.forEach(function (a) {
            const bCls = !a.done ? "badge-bases" : a.passed ? "badge-ok" : "badge-err";
            const bTxt = !a.done ? "En cours" : a.passed ? "Validé" : "Non validé";
            const scTxt = a.done && a.score !== null && a.score !== undefined ? num(a.score) + " %" : "—";
            html +=
              '<div class="detail-attempt-row">' +
                '<div class="detail-attempt-main"><strong>' + escHtml(a.module_title) + '</strong><small>' + escHtml(a.date) + (a.points && a.points !== "—" ? ' · ' + escHtml(a.points) + ' pts' : '') + '</small></div>' +
                '<div class="detail-attempt-right">' +
                  '<span class="detail-attempt-score">' + escHtml(scTxt) + '</span>' +
                  '<span class="badge ' + bCls + '">' + escHtml(bTxt) + '</span>' +
                  (a.review_href ? '<a class="btn btn-alt btn-sm" href="' + escHtml(a.review_href) + '">Résultat</a>' : '') +
                '</div>' +
              '</div>';
          });
          html += '</div>';
        } else {
          html += '<p style="margin:0;color:var(--mute);font-size:13px">Aucune tentative enregistrée pour le moment.</p>';
        }
        html += '</div>';

        bodyEl.innerHTML = html;
      })
      .catch(function () {
        if (request !== detailRequest) return;
        bodyEl.innerHTML = '<div class="alert alert-err"><span>Impossible de charger les détails de cet apprenant.</span></div>';
      });
  }

  // ==================== Admin View Bilan Filtering ====================
  function initBilanFilters() {
    const table = document.getElementById("bilan-table");
    if (!table) return;

    const pills = Array.from(document.querySelectorAll("[data-bilan-status]"));
    const modSelect = document.getElementById("bilan-module-filter");
    const searchInput = document.getElementById("bilan-search-input");
    const showingEl = document.getElementById("bilan-showing-count");
    const exportBtn = document.getElementById("bilan-export-filtered");
    const exportLabel = document.getElementById("bilan-export-label");
    const emptyFilterRow = document.getElementById("bilan-empty-filter");
    const rows = Array.from(table.querySelectorAll("tr[data-bilan-row]"));

    let activeStatus = "all";
    pills.forEach(function (p) {
      p.setAttribute("aria-pressed", p.classList.contains("active") ? "true" : "false");
      if (p.classList.contains("active")) activeStatus = p.getAttribute("data-bilan-status") || "all";
    });

    function applyFilters() {
      const modVal = modSelect ? modSelect.value : "all";
      const q = normalize(searchInput ? searchInput.value : "");
      let visible = 0;

      rows.forEach(function (row) {
        let show = true;
        if (activeStatus !== "all" && row.getAttribute("data-status") !== activeStatus) {
          show = false;
        }
        if (show && modVal && modVal !== "all" && modVal.indexOf(":") !== -1) {
          const parts = modVal.split(":");
          const cur = row.getAttribute("data-mod-" + parts[0]) || "none";
          if (parts[1] === "passed" && cur !== "passed") show = false;
          else if (parts[1] === "not_passed" && cur === "passed") show = false;
          else if (parts[1] === "failed" && cur !== "failed") show = false;
          else if (parts[1] === "none" && cur !== "none") show = false;
        }
        if (show && q) {
          const hay = normalize(row.getAttribute("data-search"));
          if (hay.indexOf(q) === -1) show = false;
        }
        row.hidden = !show;
        if (show) visible += 1;
      });

      if (showingEl) showingEl.textContent = visible + " / " + rows.length + " affichés";
      if (emptyFilterRow) emptyFilterRow.hidden = !(rows.length > 0 && visible === 0);

      if (exportBtn) {
        const params = new URLSearchParams();
        if (activeStatus !== "all") params.set("status", activeStatus);
        if (modVal && modVal !== "all") params.set("module", modVal);
        if (q) params.set("q", q);
        const qs = params.toString();
        exportBtn.href = "/admin/bilan-global.csv" + (qs ? "?" + qs : "");
        if (exportLabel) {
          exportLabel.textContent = qs
            ? "Exporter la sélection (" + visible + ") (CSV)"
            : "Exporter la sélection (CSV)";
        }
      }
    }

    pills.forEach(function (p) {
      p.addEventListener("click", function () {
        activeStatus = p.getAttribute("data-bilan-status") || "all";
        pills.forEach(function (other) {
          other.classList.toggle("active", other === p);
          other.setAttribute("aria-pressed", other === p ? "true" : "false");
        });
        applyFilters();
      });
    });

    if (modSelect) modSelect.addEventListener("change", applyFilters);
    if (searchInput) searchInput.addEventListener("input", applyFilters);
    applyFilters();
  }

  document.addEventListener("DOMContentLoaded", function () {
    syncThemeSwitch();
    initForms();
    initUploads();
    initCompose();
    restoreSearch();
    initCertificatePreview();
    initCodeWindowAnimation();
    initScrollSpy();
    initQuizCounter();
    initAdminCharts();
    initBilanFilters();
  });
})();

/* ENSET Mohammedia · Plateforme Python — Interactive behaviors */
(function () {
  "use strict";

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
      const hay = normalize(card.textContent);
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

  function closeModals() {
    document.querySelectorAll("[data-modal]").forEach(function (m) {
      m.hidden = true;
    });
    document.body.style.overflow = "";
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
      if (modal) {
        modal.hidden = false;
        document.body.style.overflow = "hidden";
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
      const nav = document.getElementById("mobile-nav");
      if (nav) {
        const opening = nav.hidden;
        nav.hidden = !opening;
        mobileTrigger.setAttribute("aria-expanded", opening ? "true" : "false");
      }
      return;
    }

    const mobileLink = ev.target.closest("#mobile-nav a");
    if (mobileLink) {
      const nav = document.getElementById("mobile-nav");
      const btn = document.querySelector("[data-mobile-toggle]");
      if (nav) nav.hidden = true;
      if (btn) btn.setAttribute("aria-expanded", "false");
    }

    if (!ev.target.closest(".popover-wrap")) {
      closePopovers();
    }
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") {
      closePopovers();
      closeModals();
    }
  });

  // Search Enter key: scroll to #modules or redirect to base#modules
  document.querySelectorAll("[data-search-input]").forEach(function (input) {
    input.addEventListener("keydown", function (ev) {
      if (ev.key !== "Enter") return;
      const section = document.getElementById("modules");
      if (section) {
        ev.preventDefault();
        window.findModules(input.value);
        section.scrollIntoView({ behavior: "smooth", block: "start" });
      } else {
        const base = input.getAttribute("data-search-base") || "/";
        window.location.href = base + "#modules";
      }
    });
  });

  // ==================== Certificate Live Preview ====================
  function initCertificatePreview() {
    const nameInput = document.getElementById("cert-name");
    const dateInput = document.getElementById("cert-date");
    const trackSelect = document.getElementById("cert-track");
    const previewName = document.getElementById("cert-preview-name");
    const previewDate = document.getElementById("cert-preview-date");
    const previewTrack = document.getElementById("cert-preview-track");
    const previewDesc = document.getElementById("cert-preview-desc");
    const previewId = document.getElementById("cert-preview-id");
    const downloadBtn = document.getElementById("cert-download-btn");
    const btnLabel = document.getElementById("cert-btn-label");
    const iconDl = document.getElementById("cert-btn-icon-dl");
    const iconGo = document.getElementById("cert-btn-icon-go");
    const noteEl = document.getElementById("cert-status-note");

    if (!nameInput || !previewName) return;

    function update() {
      const nameVal = nameInput.value.trim() || "VOTRE NOM";
      previewName.textContent = nameVal.toUpperCase();

      if (dateInput && previewDate) {
        previewDate.textContent = dateInput.value.trim() || "—";
      }

      if (trackSelect) {
        const opt = trackSelect.options[trackSelect.selectedIndex];
        if (opt) {
          if (previewTrack) previewTrack.textContent = opt.dataset.subtitle || opt.text;
          if (previewDesc) {
            previewDesc.textContent =
              opt.dataset.desc ||
              "Pour avoir validé avec succès l'ensemble des modules de la formation Python à l'ENSET Mohammedia.";
          }
          if (previewId) {
            previewId.textContent = opt.dataset.certId || "APERÇU · IDENTIFIANT ATTRIBUÉ À LA RÉUSSITE";
          }
          if (downloadBtn) {
            const href = opt.dataset.href;
            const locked = opt.dataset.locked === "1";
            if (href && !locked) {
              downloadBtn.setAttribute("href", href);
              downloadBtn.setAttribute("aria-disabled", "false");
              downloadBtn.classList.remove("is-locked");
              if (btnLabel) btnLabel.textContent = "Télécharger le certificat (PDF)";
              if (iconDl) iconDl.removeAttribute("hidden");
              if (iconGo) iconGo.setAttribute("hidden", "");
              if (noteEl) noteEl.textContent = "Certificat officiel prêt au téléchargement.";
            } else if (href && locked) {
              downloadBtn.setAttribute("href", href);
              downloadBtn.setAttribute("aria-disabled", "false");
              downloadBtn.classList.add("is-locked");
              if (btnLabel) btnLabel.textContent = "Commencer le cours pour avoir votre certificat";
              if (iconDl) iconDl.setAttribute("hidden", "");
              if (iconGo) iconGo.removeAttribute("hidden");
              if (noteEl) {
                noteEl.textContent =
                  opt.dataset.note ||
                  "Aperçu indicatif : le PDF officiel est délivré après validation (≥ 70 %).";
              }
            }
          }
        }
      }
    }

    nameInput.addEventListener("input", update);
    if (dateInput) dateInput.addEventListener("input", update);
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
    function update() {
      const answered = form.querySelectorAll('input[type="radio"]:checked').length;
      counter.textContent = answered + " / " + total + " questions répondues";
    }
    form.addEventListener("change", update);
    update();
  }

  // ==================== Looping Hero IDE Animation ====================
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

      codeEl.classList.remove("code-fading");
      termEl.classList.remove("code-fading");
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
        termEl.appendChild(makeCaret("term-caret"));

        wait(2900, token, function () {
          codeEl.classList.add("code-fading");
          termEl.classList.add("code-fading");
          wait(300, token, startCycle);
        });
      }

      wait(260, token, stepCode);
    }

    function maybeResume() {
      if (!document.hidden && isVisible && !isRunning) {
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

    function render(periodKey) {
      const series = timeline[periodKey] || timeline["6m"];
      if (!series || !series.points || !series.points.length) return;
      if (subtitleEl && series.subtitle) subtitleEl.textContent = series.subtitle;

      const pts = series.points;
      const W = 600, H = 220;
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
        }, v + "%"));
      });

      const coords = pts.map(function (p, i) {
        const ratio = pts.length > 1 ? i / (pts.length - 1) : 0.5;
        const val = Math.max(0, Math.min(100, Number(p.value) || 0));
        return {
          x: padL + ratio * plotW,
          y: padT + plotH * (1 - val / 100),
          label: p.label || "",
          value: val,
        };
      });

      // Smooth cubic bezier path
      let lineD = "M " + coords[0].x.toFixed(1) + " " + coords[0].y.toFixed(1);
      for (let i = 0; i < coords.length - 1; i++) {
        const p0 = coords[i];
        const p1 = coords[i + 1];
        const cx = ((p0.x + p1.x) / 2).toFixed(1);
        lineD += " C " + cx + " " + p0.y.toFixed(1) + ", " + cx + " " + p1.y.toFixed(1) + ", " + p1.x.toFixed(1) + " " + p1.y.toFixed(1);
      }

      const last = coords[coords.length - 1];
      const baseY = (padT + plotH).toFixed(1);
      const areaD = lineD + " L " + last.x.toFixed(1) + " " + baseY + " L " + coords[0].x.toFixed(1) + " " + baseY + " Z";

      svg.appendChild(el("path", { d: areaD, fill: "url(#adminAreaGrad)" }));
      svg.appendChild(el("path", { d: lineD, fill: "none", stroke: "#3b82f6", "stroke-width": "2.6", "stroke-linecap": "round" }));

      // Points and X-axis labels
      coords.forEach(function (c, idx) {
        const isLast = idx === coords.length - 1;
        if (isLast) {
          svg.appendChild(el("circle", { cx: c.x, cy: c.y, r: "8", fill: "#3b82f6", opacity: "0.22" }));
        }
        svg.appendChild(el("circle", {
          cx: c.x, cy: c.y, r: isLast ? "4.5" : "3.5",
          fill: "#60a5fa", stroke: "#1d4ed8", "stroke-width": "1.5",
        }));
        svg.appendChild(el("text", {
          x: c.x, y: H - 8,
          "text-anchor": "middle",
          class: "admin-chart-axis",
        }, c.label));
      });

      // Floating pill badge above last data point
      const pillText = last.value.toFixed(1).replace(/\.0$/, "") + "%";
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
          b.setAttribute("aria-selected", active ? "true" : "false");
        });
        render(btn.getAttribute("data-period") || "6m");
      });
    });

    render("6m");
  }

  document.addEventListener("DOMContentLoaded", function () {
    syncThemeSwitch();
    initCertificatePreview();
    initCodeWindowAnimation();
    initScrollSpy();
    initQuizCounter();
    initAdminCharts();
  });
})();

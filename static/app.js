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
              if (noteEl) noteEl.textContent = "Certificat officiel prêt au téléchargement.";
            } else if (href && locked) {
              downloadBtn.setAttribute("href", href);
              downloadBtn.setAttribute("aria-disabled", "false");
              downloadBtn.classList.add("is-locked");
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

  document.addEventListener("DOMContentLoaded", function () {
    syncThemeSwitch();
    initCertificatePreview();
    initScrollSpy();
    initQuizCounter();
  });
})();

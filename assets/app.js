/* Interaktive Steuerung für Tabs, Vollbild-Lightbox, SC-Filter, Copy-Buttons & Navigation */
(function () {
  "use strict";

  // 1. Mobile Navigation
  const menuBtn = document.getElementById("menuToggle");
  const navLinks = document.getElementById("navLinks");
  if (menuBtn && navLinks) {
    menuBtn.addEventListener("click", () => navLinks.classList.toggle("open"));
    navLinks.querySelectorAll("a").forEach((a) => {
      a.addEventListener("click", () => navLinks.classList.remove("open"));
    });
  }

  // 2. Scroll-Spy für aktive Navigationspunkte
  const sections = document.querySelectorAll("section[id]");
  const navItems = document.querySelectorAll(".nav-links a[href^='#']");
  const onScroll = () => {
    const pos = window.scrollY + 120;
    let current = "";
    sections.forEach((sec) => {
      if (pos >= sec.offsetTop) current = sec.id;
    });
    navItems.forEach((a) => {
      a.classList.toggle("active", a.getAttribute("href") === "#" + current);
    });
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // 3. Grafik-Showcase Tabs (Adsorption & Absorption)
  document.querySelectorAll(".showcase").forEach((showcase) => {
    const buttons = showcase.querySelectorAll(".tab-btn");
    const panels = showcase.querySelectorAll(".tab-panel");
    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.tab;
        buttons.forEach((b) => b.classList.toggle("active", b === btn));
        panels.forEach((p) => p.classList.toggle("active", p.id === target));
      });
    });

    // "Vollbild / Zoom"-Button in der Leiste öffnet das aktuell aktive Bild
    const zoomBtn = showcase.querySelector(".zoom-hint-btn");
    if (zoomBtn) {
      zoomBtn.addEventListener("click", () => {
        const activeImg = showcase.querySelector(".tab-panel.active .figure-frame img");
        if (activeImg) openLightbox(activeImg.src, activeImg.dataset.caption || activeImg.alt);
      });
    }
  });

  // 4. Vollbild-Lightbox für alle 300-dpi-Abbildungen
  const lightbox = document.getElementById("lightbox");
  const lbImg = document.getElementById("lbImg");
  const lbCaption = document.getElementById("lbCaption");
  const lbStage = document.getElementById("lbStage");
  const lbClose = document.getElementById("lbClose");
  const lbZoom = document.getElementById("lbZoom");
  const lbDownload = document.getElementById("lbDownload");

  function openLightbox(src, caption) {
    if (!lightbox) return;
    lbImg.src = src;
    lbCaption.textContent = caption || "";
    if (lbDownload) lbDownload.href = src;
    lbStage.classList.remove("zoomed");
    if (lbZoom) lbZoom.textContent = "Vergrößern (190 %)";
    lightbox.classList.add("open");
    document.body.style.overflow = "hidden";
  }

  function closeLightbox() {
    if (!lightbox) return;
    lightbox.classList.remove("open");
    document.body.style.overflow = "";
  }

  function toggleZoom() {
    const zoomed = lbStage.classList.toggle("zoomed");
    if (lbZoom) lbZoom.textContent = zoomed ? "Einpassen" : "Vergrößern (190 %)";
  }

  document.querySelectorAll(".figure-frame img").forEach((img) => {
    img.addEventListener("click", () => {
      openLightbox(img.src, img.dataset.caption || img.alt);
    });
  });

  if (lbImg) lbImg.addEventListener("click", toggleZoom);
  if (lbZoom) lbZoom.addEventListener("click", toggleZoom);
  if (lbClose) lbClose.addEventListener("click", closeLightbox);
  if (lightbox) {
    lightbox.addEventListener("click", (e) => {
      if (e.target === lightbox) closeLightbox();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLightbox();
  });

  // 5. Filter in der Superkomponenten-Galerie
  const filterBtns = document.querySelectorAll(".filter-btn");
  const scCards = document.querySelectorAll(".sc-card");
  filterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const f = btn.dataset.filter;
      filterBtns.forEach((b) => b.classList.toggle("active", b === btn));
      scCards.forEach((c) => {
        const match = f === "all" || c.dataset.model === f || c.dataset.model === "both";
        c.classList.toggle("hidden", !match);
      });
    });
  });

  // 6. Kopieren-Buttons für Code-Blöcke
  document.querySelectorAll(".copy-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const code = btn.parentElement.querySelector("pre").innerText;
      navigator.clipboard.writeText(code).then(() => {
        const orig = btn.textContent;
        btn.textContent = "Kopiert ✓";
        setTimeout(() => (btn.textContent = orig), 1600);
      });
    });
  });
})();

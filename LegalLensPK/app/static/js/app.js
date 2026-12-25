// LegalLens PK UI interactions: Theme toggle (light/dark), confirmation modal, and loading states.
document.addEventListener("DOMContentLoaded", () => {
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("ll_theme") || "light";

  const applyTheme = (theme) => {
    root.setAttribute("data-theme", theme);
    root.setAttribute("data-bs-theme", theme);
  };

  applyTheme(savedTheme);

  const themeBtn = document.getElementById("themeToggleBtn");
  const updateThemeIcon = (theme) => {
    if (!themeBtn) return;
    if (theme === "dark") {
      themeBtn.innerHTML = '<i class="bi bi-sun-fill text-warning"></i><span class="d-none d-xl-inline ms-1">Light</span>';
      themeBtn.setAttribute("title", "Switch to Light Mode");
      themeBtn.setAttribute("aria-label", "Switch to Light Mode");
    } else {
      themeBtn.innerHTML = '<i class="bi bi-moon-stars-fill"></i><span class="d-none d-xl-inline ms-1">Dark</span>';
      themeBtn.setAttribute("title", "Switch to Dark Mode");
      themeBtn.setAttribute("aria-label", "Switch to Dark Mode");
    }
  };
  updateThemeIcon(savedTheme);

  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem("ll_theme", next);
      updateThemeIcon(next);
    });
  }

  // Loading spinner for AI / Search / Upload forms
  document.querySelectorAll("form[data-loading]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector('button[type="submit"], input[type="submit"]');
      if (btn) {
        btn.disabled = true;
        if (btn.tagName === "BUTTON") {
          const loadingText = form.getAttribute("data-loading") || "Processing...";
          btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2" role="status"></span>${loadingText}`;
        }
      }
    });
  });

  // Shared confirmation dialog wiring
  const confirmModalEl = document.getElementById("confirmActionModal");
  if (confirmModalEl && typeof bootstrap !== "undefined") {
    const confirmModal = new bootstrap.Modal(confirmModalEl);
    const confirmMsgEl = document.getElementById("confirmActionMessage");
    const confirmFormEl = document.getElementById("confirmActionForm");

    document.querySelectorAll("[data-confirm-action]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.preventDefault();
        confirmFormEl.setAttribute("action", btn.getAttribute("data-confirm-action"));
        confirmMsgEl.textContent =
          btn.getAttribute("data-confirm-message") ||
          "Are you sure you want to proceed with this action?";
        confirmModal.show();
      });
    });
  }
});

/* Deutsch Karten – menu kolekcji (⋮), popup potwierdzenia usuwania i wyszukiwarka fiszek.
 * Strony działają też bez JS: menu to <details>, usuwanie kolekcji prowadzi wtedy
 * do osobnej strony z potwierdzeniem, a wyszukiwarka wysyła zapytanie do serwera. */
(function () {
  "use strict";

  /* ---------- Menu ⋮ przy kolekcjach ---------- */

  const menus = Array.from(document.querySelectorAll("[data-menu]"));

  function closeMenus(except) {
    menus.forEach((menu) => {
      if (menu !== except) menu.open = false;
    });
  }

  menus.forEach((menu) => {
    menu.addEventListener("toggle", () => {
      if (menu.open) closeMenus(menu);
    });
  });

  // pointerdown zamiast click: na iOS „click” nie dociera do document z niepodpiętych elementów.
  document.addEventListener("pointerdown", (event) => {
    menus.forEach((menu) => {
      if (menu.open && !menu.contains(event.target)) menu.open = false;
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const open = menus.find((menu) => menu.open);
    if (open) {
      open.open = false;
      open.querySelector("summary").focus();
    }
  });

  /* ---------- Popup potwierdzenia ---------- */

  const dialog = document.getElementById("confirm-dialog");
  const canUseDialog = dialog && typeof dialog.showModal === "function";
  let pendingForm = null;

  function openConfirm(trigger, action, form) {
    if (!canUseDialog) return false;
    pendingForm = form || null;
    document.getElementById("confirm-dialog-title").textContent = trigger.dataset.confirmTitle || "Na pewno?";
    document.getElementById("confirm-dialog-text").textContent = trigger.dataset.confirmText || "";
    document.getElementById("confirm-dialog-ok").textContent = trigger.dataset.confirmOk || "Usuń";
    document.getElementById("confirm-dialog-form").action = action;
    closeMenus(null);
    dialog.showModal();
    // Fokus na „Anuluj” – przypadkowe Enter/dotknięcie nic nie usuwa.
    dialog.querySelector("[data-dialog-cancel]").focus();
    return true;
  }

  if (canUseDialog) {
    dialog.querySelector("[data-dialog-cancel]").addEventListener("click", () => dialog.close());
    // Dotknięcie tła (poza okienkiem) zamyka popup.
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener("close", () => {
      pendingForm = null;
    });
    document.getElementById("confirm-dialog-form").addEventListener("submit", (event) => {
      if (pendingForm) {
        // Usuwanie fiszki: wysyłamy oryginalny formularz (z aktualnym wyszukiwaniem).
        event.preventDefault();
        const form = pendingForm;
        dialog.close();
        HTMLFormElement.prototype.submit.call(form);
      }
      // Usuwanie kolekcji: formularz popupu idzie POST-em pod adres z linku.
    });
  }

  document.querySelectorAll("a[data-confirm]").forEach((link) => {
    link.addEventListener("click", (event) => {
      if (openConfirm(link, link.href)) event.preventDefault();
    });
  });

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (openConfirm(form, form.action, form)) event.preventDefault();
    });
  });

  /* ---------- Wyszukiwarka fiszek ---------- */

  const search = document.querySelector("[data-card-search]");
  if (!search) return;

  const rows = Array.from(document.querySelectorAll("[data-card-row]"));
  const status = document.querySelector("[data-search-status]");
  const empty = document.querySelector("[data-search-empty]");
  const defaultStatus = "Wybierz fiszkę, aby ją zmienić albo usunąć.";

  function normalize(text) {
    return text
      .toLowerCase()
      .replace(/ß/g, "ss")
      .replace(/ł/g, "l")
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .trim();
  }

  const haystacks = rows.map((row) => normalize(row.dataset.search || ""));

  function applyFilter() {
    const needle = normalize(search.value);
    let shown = 0;
    rows.forEach((row, i) => {
      const match = !needle || haystacks[i].includes(needle);
      row.hidden = !match;
      if (match) shown += 1;
    });
    if (empty) empty.hidden = shown > 0;
    if (status) status.textContent = needle ? `Pasujące fiszki: ${shown} z ${rows.length}.` : defaultStatus;
    // Po zapisie/usunięciu wracamy do tej samej listy wyników.
    document.querySelectorAll("input[data-q]").forEach((input) => {
      input.value = search.value.trim();
    });
    const url = new URL(window.location.href);
    if (search.value.trim()) url.searchParams.set("q", search.value.trim());
    else url.searchParams.delete("q");
    url.searchParams.delete("dodano");
    history.replaceState(null, "", url.pathname + url.search + url.hash);
  }

  search.addEventListener("input", applyFilter);
  if (search.value) applyFilter(); // np. tekst przywrócony przez przeglądarkę po powrocie
  const searchForm = document.querySelector("[data-card-search-form]");
  searchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    applyFilter();
    search.blur(); // chowa klawiaturę na telefonie/iPadzie
  });
  const submitBtn = searchForm.querySelector("[data-search-submit]");
  if (submitBtn) submitBtn.hidden = true;

  /* ---------- Wybór fiszki: otwarta tylko jedna naraz ---------- */

  const items = Array.from(document.querySelectorAll("[data-card-item]"));
  items.forEach((item) => {
    item.addEventListener("toggle", () => {
      if (!item.open) return;
      items.forEach((other) => {
        if (other !== item) other.open = false;
      });
    });
  });

  // Po zapisie (#fiszka-ID) pokaż zmienioną fiszkę.
  const target = location.hash.match(/^#fiszka-(\d+)$/) && document.getElementById(location.hash.slice(1));
  if (target) target.classList.add("is-highlighted");
})();

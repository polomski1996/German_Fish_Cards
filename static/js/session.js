/* Ekran sesji nauki – Deutsch Karten.
 * Czysty JS, bez zależności. Stan sesji trzymany w localStorage (odporny na zamknięcie aplikacji). */
(function () {
  "use strict";

  var root = document.getElementById("study-app");
  if (!root) return;

  var DECK_ID = Number(root.dataset.deckId);
  var CARDS_URL = root.dataset.cardsUrl;
  var SAVE_URL = root.dataset.saveUrl;
  var HOME_URL = root.dataset.homeUrl;
  // Etykiety stron fiszki (DE/PL albo własne, np. „Pojęcie” / „Definicja”).
  var FRONT_LABEL = root.dataset.frontLabel || "DE";
  var BACK_LABEL = root.dataset.backLabel || "PL";
  var FRONT_LANG = root.dataset.frontLang || "";
  var BACK_LANG = root.dataset.backLang || "";
  var STATE_KEY = "karten:session:" + DECK_ID;
  var DIRECTION_KEY = "karten:direction";
  var STATE_VERSION = 1;
  var MAX_SESSION_MS = 6 * 60 * 60 * 1000 - 60 * 1000; // serwer akceptuje maks. 6 h

  var el = {
    status: document.getElementById("status"),
    stage: document.getElementById("stage"),
    card: document.getElementById("flashcard"),
    frontLang: document.getElementById("front-lang"),
    frontText: document.getElementById("front-text"),
    backLang: document.getElementById("back-lang"),
    backText: document.getElementById("back-text"),
    wrong: document.getElementById("btn-wrong"),
    right: document.getElementById("btn-right"),
    timer: document.getElementById("timer"),
    progress: document.getElementById("progress"),
    progressFill: document.getElementById("progress-fill"),
    endBtn: document.getElementById("end-btn"),
    dirButtons: Array.prototype.slice.call(document.querySelectorAll("[data-direction]")),
    modalEnd: document.getElementById("modal-end"),
    modalEndText: document.getElementById("modal-end-text"),
    modalResume: document.getElementById("modal-resume"),
    modalResumeText: document.getElementById("modal-resume-text"),
    modalError: document.getElementById("modal-error"),
    modalErrorText: document.getElementById("modal-error-text"),
  };

  var cardsById = {};
  var state = null;
  var flipped = false;
  var revealed = false;
  var saving = false;
  var timerHandle = null;

  /* ---------- localStorage (zawsze w try/catch) ---------- */

  function storageGet(key) {
    try {
      var raw = window.localStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  function storageSet(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch (e) { /* brak miejsca / tryb prywatny – trudno */ }
  }

  function storageRemove(key) {
    try {
      window.localStorage.removeItem(key);
    } catch (e) { /* ignoruj */ }
  }

  function persist() {
    if (state) storageSet(STATE_KEY, state);
  }

  /* ---------- Narzędzia ---------- */

  function shuffle(list) {
    var a = list.slice();
    for (var i = a.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  }

  function pad(n) { return n < 10 ? "0" + n : String(n); }

  function formatElapsed(ms) {
    var total = Math.max(0, Math.floor(ms / 1000));
    var h = Math.floor(total / 3600);
    var m = Math.floor((total % 3600) / 60);
    var s = total % 60;
    return (h ? h + ":" + pad(m) : pad(m)) + ":" + pad(s);
  }

  function getCookie(name) {
    var parts = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < parts.length; i++) {
      var c = parts[i].trim();
      if (c.indexOf(name + "=") === 0) return decodeURIComponent(c.slice(name.length + 1));
    }
    return "";
  }

  function vibrate(pattern) {
    try {
      if (navigator.vibrate) navigator.vibrate(pattern);
    } catch (e) { /* brak wsparcia */ }
  }

  function preferredDirection() {
    var d = storageGet(DIRECTION_KEY);
    return d === "pl_de" ? "pl_de" : "de_pl";
  }

  /* ---------- Modale ---------- */

  var openModalEl = null;

  function openModal(modal) {
    openModalEl = modal;
    modal.hidden = false;
    var primary = modal.querySelector(".btn--primary:not([hidden])");
    if (primary) primary.focus();
  }

  function closeModal(modal) {
    modal.hidden = true;
    if (openModalEl === modal) openModalEl = null;
  }

  /* ---------- Stan sesji ---------- */

  function newState(cardIds) {
    var direction = preferredDirection();
    var now = Date.now();
    return {
      v: STATE_VERSION,
      deckId: DECK_ID,
      order: shuffle(cardIds),
      index: 0,
      answers: [],
      startedAt: now,
      lastActivity: now,
      startDirection: direction,
      direction: direction,
      endedAt: null,
    };
  }

  function isValidState(s) {
    return s && s.v === STATE_VERSION && s.deckId === DECK_ID && Array.isArray(s.order) &&
      Array.isArray(s.answers) && typeof s.startedAt === "number" && typeof s.index === "number";
  }

  function startNew() {
    state = newState(Object.keys(cardsById).map(Number));
    persist();
    begin();
  }

  function begin() {
    el.status.hidden = true;
    el.stage.hidden = false;
    updateDirectionButtons();
    startTimer();
    if (state.endedAt) {
      submit();
      return;
    }
    if (state.index >= state.order.length) {
      finish();
      return;
    }
    renderCard(false);
  }

  /* ---------- Widok ---------- */

  function currentCard() {
    return cardsById[state.order[state.index]] || null;
  }

  function setFlipped(value, animate) {
    flipped = value;
    if (!animate) {
      el.card.classList.add("no-anim");
      el.card.classList.toggle("is-flipped", value);
      void el.card.offsetWidth; // wymuszenie reflow, żeby nie animować powrotu
      el.card.classList.remove("no-anim");
    } else {
      el.card.classList.toggle("is-flipped", value);
    }
    el.card.setAttribute("aria-label", value ? "Pokaż przód fiszki" : "Odwróć fiszkę");
  }

  function setRevealed(value) {
    revealed = value;
    el.wrong.disabled = !value;
    el.right.disabled = !value;
  }

  function renderCard(animate) {
    var card = currentCard();
    if (!card) return;
    var dePl = state.direction === "de_pl";
    setFlipped(false, animate);
    setRevealed(false);
    el.frontLang.textContent = dePl ? FRONT_LABEL : BACK_LABEL;
    el.backLang.textContent = dePl ? BACK_LABEL : FRONT_LABEL;
    el.frontText.textContent = dePl ? card.german : card.polish;
    el.backText.textContent = dePl ? card.polish : card.german;
    // Dłuższe treści (np. definicje we własnych kolekcjach) dostają mniejszą czcionkę.
    el.frontText.classList.toggle("is-long", el.frontText.textContent.length > 60);
    el.backText.classList.toggle("is-long", el.backText.textContent.length > 60);
    el.frontText.lang = dePl ? FRONT_LANG : BACK_LANG;
    el.backText.lang = dePl ? BACK_LANG : FRONT_LANG;
    updateProgress();
  }

  function updateProgress() {
    var total = state.order.length;
    var shown = Math.min(state.index + 1, total);
    el.progress.textContent = shown + " / " + total;
    el.progressFill.style.width = (total ? (state.index / total) * 100 : 0) + "%";
  }

  function updateDirectionButtons() {
    el.dirButtons.forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.dataset.direction === state.direction ? "true" : "false");
    });
  }

  function tickTimer() {
    if (!state) return;
    var end = state.endedAt || Date.now();
    el.timer.textContent = formatElapsed(end - state.startedAt);
  }

  function startTimer() {
    tickTimer();
    if (timerHandle) clearInterval(timerHandle);
    timerHandle = setInterval(tickTimer, 500);
  }

  /* ---------- Akcje ---------- */

  function flip() {
    if (!state || state.endedAt || saving || openModalEl) return;
    setFlipped(!flipped, true);
    if (flipped) setRevealed(true);
  }

  function answer(correct) {
    if (!state || state.endedAt || saving || openModalEl || !revealed) return;
    var card = currentCard();
    if (!card) return;
    state.answers.push({ card_id: card.id, was_correct: correct, direction: state.direction });
    state.index += 1;
    state.lastActivity = Date.now();
    persist();
    vibrate(correct ? 12 : [25, 40, 25]);
    if (state.index >= state.order.length) {
      updateProgress();
      el.progressFill.style.width = "100%";
      finish();
    } else {
      renderCard(false);
    }
  }

  function setDirection(direction) {
    if (!state || state.endedAt || direction === state.direction) return;
    state.direction = direction;
    storageSet(DIRECTION_KEY, direction);
    persist();
    updateDirectionButtons();
    renderCard(false);
  }

  function requestEnd() {
    if (!state || saving) return;
    if (state.answers.length === 0) {
      el.modalEndText.textContent = "Nie udzielono jeszcze żadnej odpowiedzi – sesja nie zostanie zapisana.";
    } else {
      el.modalEndText.textContent = "Zapiszemy " + state.answers.length + " z " + state.order.length +
        " odpowiedzi.";
    }
    openModal(el.modalEnd);
  }

  function confirmEnd() {
    closeModal(el.modalEnd);
    if (state.answers.length === 0) {
      storageRemove(STATE_KEY);
      window.location.href = HOME_URL;
      return;
    }
    finish();
  }

  function finish() {
    if (!state.endedAt) {
      state.endedAt = Date.now();
      persist();
    }
    tickTimer();
    setRevealed(false);
    submit();
  }

  function showStatus(text) {
    el.status.textContent = text;
    el.status.hidden = false;
  }

  function submit() {
    if (saving) return;
    if (!state.answers.length) {
      storageRemove(STATE_KEY);
      window.location.href = HOME_URL;
      return;
    }
    saving = true;
    el.stage.hidden = true;
    showStatus("Zapisywanie wyników…");

    var payload = {
      deck_id: DECK_ID,
      started_at: new Date(state.startedAt).toISOString(),
      ended_at: new Date(state.endedAt).toISOString(),
      start_direction: state.startDirection,
      answers: state.answers,
    };

    fetch(SAVE_URL, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-CSRFToken": getCookie("csrftoken"),
      },
      body: JSON.stringify(payload),
    })
      .then(function (response) {
        return response.json().catch(function () { return {}; }).then(function (data) {
          return { ok: response.ok, status: response.status, data: data };
        });
      })
      .then(function (res) {
        if (res.ok && res.data.redirect_url) {
          storageRemove(STATE_KEY);
          window.location.href = res.data.redirect_url;
          return;
        }
        var msg;
        if (res.status === 401 || res.status === 403) {
          msg = "Twoja sesja logowania wygasła. Zaloguj się ponownie – odpowiedzi zostały zapisane na tym urządzeniu.";
        } else if (res.data && res.data.error) {
          msg = "Serwer odrzucił dane: " + res.data.error;
        } else {
          msg = "Serwer zwrócił błąd (" + res.status + "). Twoje odpowiedzi są zapisane na tym urządzeniu.";
        }
        saveFailed(msg);
      })
      .catch(function () {
        saveFailed("Brak połączenia z internetem. Twoje odpowiedzi są zapisane na tym urządzeniu.");
      });
  }

  function saveFailed(message) {
    saving = false;
    showStatus("Wyniki nie zostały jeszcze zapisane.");
    el.modalErrorText.textContent = message;
    openModal(el.modalError);
  }

  /* ---------- Start ---------- */

  function loadCards() {
    showStatus("Ładowanie fiszek…");
    return fetch(CARDS_URL, { credentials: "same-origin", headers: { "Accept": "application/json" } })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(function (data) {
        cardsById = {};
        (data.cards || []).forEach(function (c) { cardsById[c.id] = c; });
        if (!data.cards || !data.cards.length) {
          showStatus("Ten zestaw nie ma jeszcze fiszek.");
          return;
        }
        restoreOrStart();
      })
      .catch(function () {
        el.status.innerHTML = "";
        el.status.appendChild(document.createTextNode("Nie udało się pobrać fiszek. "));
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn--primary btn--small";
        btn.textContent = "Spróbuj ponownie";
        btn.addEventListener("click", loadCards);
        el.status.appendChild(btn);
        el.status.hidden = false;
      });
  }

  function restoreOrStart() {
    var saved = storageGet(STATE_KEY);
    if (!isValidState(saved)) {
      storageRemove(STATE_KEY);
      startNew();
      return;
    }
    // Usuń z kolejki karty, których już nie ma w zestawie (pozostaw odpowiedzi tylko dla istniejących).
    var answeredIds = saved.answers.map(function (a) { return a.card_id; });
    saved.answers = saved.answers.filter(function (a) { return cardsById[a.card_id]; });
    var remaining = saved.order.slice(saved.index).filter(function (id) { return cardsById[id]; });
    var done = saved.order.slice(0, saved.index).filter(function (id) {
      return cardsById[id] && answeredIds.indexOf(id) !== -1;
    });
    saved.order = done.concat(remaining);
    saved.index = done.length;

    if (!saved.answers.length) {
      storageRemove(STATE_KEY);
      startNew();
      return;
    }
    // Zbyt stara, niezakończona sesja – zamknij ją na czasie ostatniej odpowiedzi.
    if (!saved.endedAt && Date.now() - saved.startedAt > MAX_SESSION_MS) {
      saved.endedAt = Math.min(saved.lastActivity || saved.startedAt, saved.startedAt + MAX_SESSION_MS);
    }
    state = saved;
    persist();

    var resumeBtn = el.modalResume.querySelector('[data-action="resume"]');
    if (state.endedAt) {
      el.modalResumeText.textContent = "Masz zakończoną, ale niezapisaną sesję w tym zestawie (" +
        state.answers.length + " odpowiedzi).";
      resumeBtn.textContent = "Zapisz wyniki";
    } else {
      el.modalResumeText.textContent = "Masz przerwaną sesję w tym zestawie: " + state.answers.length +
        " z " + state.order.length + " fiszek.";
      resumeBtn.textContent = "Kontynuuj przerwaną sesję";
    }
    el.status.hidden = true;
    updateDirectionButtons();
    updateProgress();
    tickTimer();
    openModal(el.modalResume);
  }

  /* ---------- Zdarzenia ---------- */

  el.card.addEventListener("click", flip);
  el.wrong.addEventListener("click", function () { answer(false); });
  el.right.addEventListener("click", function () { answer(true); });
  el.endBtn.addEventListener("click", requestEnd);
  el.dirButtons.forEach(function (btn) {
    btn.addEventListener("click", function () { setDirection(btn.dataset.direction); });
  });

  document.addEventListener("click", function (e) {
    var target = e.target.closest("[data-action]");
    if (!target) return;
    switch (target.dataset.action) {
      case "cancel-end":
        closeModal(el.modalEnd);
        break;
      case "confirm-end":
        confirmEnd();
        break;
      case "resume":
        closeModal(el.modalResume);
        begin();
        break;
      case "restart":
        closeModal(el.modalResume);
        storageRemove(STATE_KEY);
        startNew();
        break;
      case "retry":
        closeModal(el.modalError);
        submit();
        break;
    }
  });

  document.addEventListener("keydown", function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (openModalEl) {
      if (e.key === "Escape" && openModalEl === el.modalEnd) closeModal(el.modalEnd);
      return;
    }
    if (e.key === " " || e.key === "Spacebar") {
      e.preventDefault();
      if (e.repeat) return;
      if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
      flip();
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      answer(false);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      answer(true);
    }
  });

  // Po powrocie do aplikacji (iOS zamraża timery w tle) – natychmiast odśwież czas.
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) tickTimer();
  });
  window.addEventListener("pageshow", tickTimer);

  loadCards();
})();

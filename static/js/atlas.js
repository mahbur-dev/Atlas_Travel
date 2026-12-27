/* Small progressive enhancements; everything works without JavaScript. */
(function () {
  "use strict";

  // Auto-submit the language selector. The chosen option carries the target
  // URL, so ``set_language`` never has to translate the current prefixed path
  // (that translation is a no-op when the language cookie already holds the
  // chosen language, leaving the visitor on the old page).
  document.querySelectorAll("select.js-autosubmit").forEach(function (select) {
    select.addEventListener("change", function () {
      const option = select.options[select.selectedIndex];
      const next = option && option.dataset ? option.dataset.url : null;
      if (next && select.form) {
        const field = select.form.querySelector('input[name="next"]');
        if (field) field.value = next;
      }
      if (select.form) select.form.submit();
    });
  });

  // HTMX: include the CSRF token on every non-GET request.
  document.body.addEventListener("htmx:configRequest", function (event) {
    var token = document.querySelector("input[name=csrfmiddlewaretoken]");
    if (token) event.detail.headers["X-CSRFToken"] = token.value;
  });

  // Confirm destructive actions declared with data-confirm.
  document.body.addEventListener("submit", function (event) {
    var message = event.target.getAttribute("data-confirm");
    if (message && !window.confirm(message)) event.preventDefault();
  });

  // ---------------------------------------------------------------------
  // SW-14 — search autocomplete.
  //
  // Progressive enhancement over the existing GET form: the endpoint is the
  // existing ``/api/v1/search/autocomplete/`` (2-character minimum, at most 8
  // suggestions, published records only). Without JavaScript the form submits
  // exactly as before. All copy comes from data attributes so the markup is
  // translated by Django.
  // ---------------------------------------------------------------------
  document.querySelectorAll("[data-autocomplete]").forEach(function (root) {
    var input = root.querySelector('input[type="search"], input[name="q"]');
    var list = root.querySelector(".atlas-autocomplete-list");
    var status = root.querySelector(".atlas-autocomplete-status");
    if (!input || !list) return;

    var url = root.getAttribute("data-url");
    var minChars = parseInt(root.getAttribute("data-min-chars") || "2", 10);
    var copy = {
      loading: root.getAttribute("data-loading") || "Loading…",
      empty: root.getAttribute("data-empty") || "No matches.",
      error: root.getAttribute("data-error") || "Suggestions are unavailable."
    };
    // The endpoint returns a machine code (DESTINATION/PACKAGE/HOTEL); the
    // badge shows the translated label from the page.
    var kindLabels = {
      destination: root.getAttribute("data-kind-destination"),
      package: root.getAttribute("data-kind-package"),
      hotel: root.getAttribute("data-kind-hotel"),
      activity: root.getAttribute("data-kind-activity"),
      guide: root.getAttribute("data-kind-guide")
    };
    var timer = null;
    var controller = null;
    var options = [];
    var active = -1;
    var lastQuery = "";

    function setStatus(text) {
      if (status) status.textContent = text || "";
    }

    function close() {
      options = [];
      active = -1;
      list.hidden = true;
      list.innerHTML = "";
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    }

    function highlight(index) {
      if (!options.length) return;
      if (index < 0) index = options.length - 1;
      if (index >= options.length) index = 0;
      active = index;
      options.forEach(function (node, i) {
        var on = i === active;
        node.classList.toggle("is-active", on);
        node.setAttribute("aria-selected", on ? "true" : "false");
      });
      var current = options[active];
      if (current) {
        input.setAttribute("aria-activedescendant", current.id);
        if (current.scrollIntoView) current.scrollIntoView({ block: "nearest" });
      }
    }

    function render(items) {
      list.innerHTML = "";
      options = [];
      active = -1;
      if (!items.length) {
        list.hidden = true;
        input.setAttribute("aria-expanded", "false");
        setStatus(copy.empty);
        return;
      }
      items.forEach(function (item, i) {
        var option = document.createElement("a");
        option.className = "atlas-autocomplete-option";
        option.id = "site-search-option-" + i;
        option.href = item.url;
        option.setAttribute("role", "option");
        option.setAttribute("aria-selected", "false");
        var kind = document.createElement("span");
        kind.className = "atlas-autocomplete-kind";
        kind.textContent = kindLabels[String(item.kind || "").toLowerCase()] || item.kind || "";
        var name = document.createElement("span");
        name.className = "atlas-autocomplete-name";
        name.textContent = item.name || "";
        option.appendChild(name);
        if (item.subtitle) {
          var subtitle = document.createElement("span");
          subtitle.className = "atlas-autocomplete-subtitle";
          subtitle.textContent = item.subtitle;
          option.appendChild(subtitle);
        }
        option.appendChild(kind);
        option.addEventListener("mousedown", function (event) {
          // Keep focus in the input so blur does not close before navigation.
          event.preventDefault();
        });
        option.addEventListener("click", function () {
          window.location.href = item.url;
        });
        list.appendChild(option);
        options.push(option);
      });
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
      setStatus("");
    }

    function fetchSuggestions(query) {
      if (controller) controller.abort();
      if (typeof window.fetch !== "function" || typeof window.AbortController !== "function") {
        return;
      }
      controller = new AbortController();
      var signal = controller.signal;
      setStatus(copy.loading);
      window.fetch(url + "?q=" + encodeURIComponent(query), {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
        signal: signal
      }).then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      }).then(function (payload) {
        if (signal.aborted) return;
        render((payload && payload.data) || []);
      }).catch(function (error) {
        if (error && error.name === "AbortError") return;
        close();
        setStatus(copy.error);
      });
    }

    function schedule() {
      var query = input.value.trim();
      if (timer) window.clearTimeout(timer);
      if (query.length < minChars) {
        if (controller) controller.abort();
        close();
        setStatus("");
        return;
      }
      if (query === lastQuery) return;
      lastQuery = query;
      timer = window.setTimeout(function () { fetchSuggestions(query); }, 250);
    }

    input.addEventListener("input", schedule);
    input.addEventListener("focus", function () {
      if (input.value.trim().length >= minChars) schedule();
    });
    input.addEventListener("blur", function () {
      window.setTimeout(close, 120);
    });
    input.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown") {
        if (options.length) { event.preventDefault(); highlight(active + 1); }
      } else if (event.key === "ArrowUp") {
        if (options.length) { event.preventDefault(); highlight(active - 1); }
      } else if (event.key === "Enter") {
        if (active >= 0 && options[active]) {
          event.preventDefault();
          window.location.href = options[active].href;
        }
      } else if (event.key === "Escape") {
        if (!list.hidden) { event.preventDefault(); close(); setStatus(""); }
      }
    });
  });

  // ---------------------------------------------------------------------
  // UI v2 — password visibility, submit busy state, focus handling.
  // ---------------------------------------------------------------------
  document.querySelectorAll('input[type="password"]').forEach(function (input) {
    if (input.closest(".atlas-password")) return;
    var t = document.body.dataset;
    var wrap = document.createElement("div");
    wrap.className = "atlas-password";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    var toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "atlas-password-toggle";
    toggle.setAttribute("aria-label", t.pwShowLabel || "Show password");
    toggle.textContent = t.pwShow || "Show";
    toggle.addEventListener("click", function () {
      var revealed = input.type === "text";
      input.type = revealed ? "password" : "text";
      toggle.textContent = revealed ? (t.pwShow || "Show") : (t.pwHide || "Hide");
      toggle.setAttribute("aria-label", revealed ? (t.pwShowLabel || "Show password") : (t.pwHideLabel || "Hide password"));
    });
    wrap.appendChild(toggle);
  });

  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function () {
      var button = form.querySelector('button[type="submit"][data-loading-label]');
      if (!button || button.dataset.busy === "1") return;
      button.dataset.busy = "1";
      button.dataset.originalLabel = button.textContent;
      button.textContent = button.getAttribute("data-loading-label");
      button.setAttribute("aria-busy", "true");
      // Re-enable after a while in case validation stops the request.
      window.setTimeout(function () {
        if (button.dataset.originalLabel) {
          button.textContent = button.dataset.originalLabel;
        }
        button.removeAttribute("data-busy");
        button.removeAttribute("aria-busy");
      }, 8000);
    });
  });

  // Night counter for hotel date inputs.
  document.querySelectorAll("[data-night-counter]").forEach(function (node) {
    var checkIn = document.querySelector(node.dataset.checkIn);
    var checkOut = document.querySelector(node.dataset.checkOut);
    var output = node;
    function update() {
      if (!checkIn || !checkOut || !checkIn.value || !checkOut.value) return;
      var a = new Date(checkIn.value), b = new Date(checkOut.value);
      var nights = Math.round((b - a) / 86400000);
      output.textContent = nights > 0 ? nights + " night" + (nights > 1 ? "s" : "") : "";
    }
    if (checkIn) checkIn.addEventListener("change", update);
    if (checkOut) checkOut.addEventListener("change", update);
    update();
  });
})();

/* Unified hero search: quick shortcuts, trending destinations and live
 * autocomplete against the existing /api/v1/search/autocomplete/ endpoint. */
(function () {
  "use strict";

  var root = document.querySelector("[data-atlas-search]");
  if (!root) return;

  var form = root.querySelector("form");
  var input = root.querySelector("[data-search-input]");
  var panel = root.querySelector("[data-search-panel]");
  if (!form || !input || !panel) return;

  var shortcuts = root.querySelector("[data-search-shortcuts]");
  var trendingSection = root.querySelector("[data-search-trending]");
  var trendingList = root.querySelector("[data-trending-list]");
  var resultsSection = root.querySelector("[data-search-results]");
  var resultsList = root.querySelector("[data-results-list]");
  var statusNode = root.querySelector("[data-search-status]");

  var apiUrl = root.getAttribute("data-autocomplete-url") || "";
  var pageLanguage = root.getAttribute("data-search-language") || "";
  var messages = {
    loading: root.getAttribute("data-msg-loading") || "",
    trendingLoading: root.getAttribute("data-msg-trending-loading") || "",
    noResults: root.getAttribute("data-msg-no-results") || "",
    error: root.getAttribute("data-msg-error") || "",
    empty: root.getAttribute("data-msg-empty") || ""
  };

  var SVG_NS = "http://www.w3.org/2000/svg";
  var DEBOUNCE_MS = 250;
  var MIN_CHARS = 2;
  var ICONS = {
    destination: [
      "M10 2.2c-3 0-5.3 2.3-5.3 5.2 0 3.9 5.3 10.4 5.3 10.4s5.3-6.5 5.3-10.4c0-2.9-2.3-5.2-5.3-5.2z",
      "M10 7.4a1.8 1.8 0 100 3.6 1.8 1.8 0 000-3.6z"
    ],
    package: [
      "M4 6.5h12a1 1 0 011 1V16a1 1 0 01-1 1H4a1 1 0 01-1-1V7.5a1 1 0 011-1z",
      "M7.2 6.5V4.9A1.4 1.4 0 018.6 3.5h2.8a1.4 1.4 0 011.4 1.4v1.6"
    ],
    hotel: [
      "M3 16.5v-5a2 2 0 012-2h10a2 2 0 012 2v5",
      "M3 13h14",
      "M6.5 9.5V7.8A1.3 1.3 0 017.8 6.5h2.4a1.3 1.3 0 011.3 1.3v1.7"
    ],
    activity: [
      "M10 3.2a6.8 6.8 0 100 13.6 6.8 6.8 0 000-13.6z",
      "M13 7l-1.8 4.2L7 13l1.8-4.2z"
    ],
    guide: [
      "M4 5a2 2 0 012-2h9v14H6a2 2 0 00-2 2V5z",
      "M4 16.5A2 2 0 016 14.5h9"
    ]
  };

  var debounceTimer = null;
  var searchController = null;
  var trendingController = null;
  var trendingCache = null;
  var trendingPending = false;
  var requestSeq = 0;
  var activeIndex = -1;
  var activeNode = null;
  var optionNodes = [];
  var optionCounter = 0;

  function setStatus(text) {
    if (statusNode) statusNode.textContent = text || "";
  }

  function isOpen() {
    return !panel.hidden;
  }

  function openPanel() {
    if (panel.hidden) panel.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  function resetActive() {
    activeIndex = -1;
    activeNode = null;
    input.removeAttribute("aria-activedescendant");
    optionNodes.forEach(function (node) { node.classList.remove("is-active"); });
  }

  function closePanel() {
    if (panel.hidden) return;
    panel.hidden = true;
    input.setAttribute("aria-expanded", "false");
    resetActive();
  }

  function clearNode(node) {
    while (node && node.firstChild) node.removeChild(node.firstChild);
  }

  function svgFor(kind) {
    var svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 20 20");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.6");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    var paths = ICONS[kind] || ICONS.destination;
    paths.forEach(function (d) {
      var path = document.createElementNS(SVG_NS, "path");
      path.setAttribute("d", d);
      svg.appendChild(path);
    });
    return svg;
  }

  function makeRow(item) {
    var link = document.createElement("a");
    link.className = "atlas-search-row";
    link.href = item.url || "#";
    link.setAttribute("role", "option");
    link.setAttribute("data-search-option", "1");
    link.tabIndex = -1;

    var iconWrap = document.createElement("span");
    iconWrap.className = "atlas-search-row-icon atlas-search-row-icon--" + (item.kind || "destination");
    iconWrap.setAttribute("aria-hidden", "true");
    iconWrap.appendChild(svgFor(item.kind));

    var body = document.createElement("span");
    body.className = "atlas-search-row-body";

    var title = document.createElement("span");
    title.className = "atlas-search-row-title";
    title.textContent = item.name || "";
    body.appendChild(title);

    if (item.subtitle) {
      var subtitle = document.createElement("span");
      subtitle.className = "atlas-search-row-subtitle";
      subtitle.textContent = item.subtitle;
      body.appendChild(subtitle);
    }

    link.appendChild(iconWrap);
    link.appendChild(body);
    return link;
  }

  function makeMessageRow(text, extraClass) {
    var row = document.createElement("div");
    row.className = "atlas-search-row atlas-search-row--static" + (extraClass ? " " + extraClass : "");
    row.setAttribute("role", "presentation");
    var body = document.createElement("span");
    body.className = "atlas-search-row-body atlas-search-row-message";
    body.textContent = text || "";
    row.appendChild(body);
    return row;
  }

  function isVisibleOption(node) {
    if (!node || node.hidden) return false;
    if (node.getAttribute("aria-disabled") === "true") return false;
    if (node.disabled) return false;
    if (!node.matches("a[href], button")) return false;
    if (node.closest("[hidden]")) return false;
    if (typeof node.getClientRects === "function" && node.getClientRects().length === 0) {
      return false;
    }
    return true;
  }

  function refreshOptions() {
    optionNodes = Array.prototype.slice.call(panel.querySelectorAll("[data-search-option]")).filter(isVisibleOption);
    optionNodes.forEach(function (node) {
      if (!node.id) {
        optionCounter += 1;
        node.id = "atlas-search-option-" + optionCounter;
      }
    });
    if (activeIndex >= 0 && (!optionNodes[activeIndex] || optionNodes[activeIndex] !== activeNode)) {
      activeIndex = -1;
      activeNode = null;
      input.removeAttribute("aria-activedescendant");
    }
    if (activeIndex >= optionNodes.length) {
      activeIndex = -1;
      activeNode = null;
      input.removeAttribute("aria-activedescendant");
    }
    optionNodes.forEach(function (node) { node.classList.remove("is-active"); });
    if (activeIndex >= 0 && optionNodes[activeIndex]) {
      optionNodes[activeIndex].classList.add("is-active");
      input.setAttribute("aria-activedescendant", optionNodes[activeIndex].id);
      activeNode = optionNodes[activeIndex];
    }
    return optionNodes;
  }

  function setActive(index) {
    optionNodes.forEach(function (node) { node.classList.remove("is-active"); });
    activeIndex = index;
    activeNode = optionNodes[index] || null;
    var node = optionNodes[index];
    if (!node) {
      input.removeAttribute("aria-activedescendant");
      return;
    }
    node.classList.add("is-active");
    input.setAttribute("aria-activedescendant", node.id);
    if (typeof node.scrollIntoView === "function") {
      node.scrollIntoView({ block: "nearest" });
    }
  }

  function moveActive(delta) {
    refreshOptions();
    if (!optionNodes.length) return;
    var index = activeIndex + delta;
    if (index < 0) index = optionNodes.length - 1;
    if (index >= optionNodes.length) index = 0;
    setActive(index);
  }

  // -- trending destinations ------------------------------------------------

  function renderTrendingState() {
    if (!trendingList) return;
    clearNode(trendingList);
    if (trendingCache === null) {
      trendingList.appendChild(makeMessageRow(messages.trendingLoading, "atlas-search-row--loading"));
    } else if (!trendingCache.length) {
      trendingList.appendChild(makeMessageRow(messages.empty));
    } else {
      trendingCache.forEach(function (item) {
        trendingList.appendChild(makeRow(item));
      });
    }
    resetActive();
    refreshOptions();
  }

  function loadTrending() {
    renderTrendingState();
    if (trendingCache !== null || trendingPending || !apiUrl) return;
    trendingPending = true;
    renderTrendingState();
    var url = apiUrl + (apiUrl.indexOf("?") === -1 ? "?" : "&") + "mode=trending";
    if (pageLanguage) {
      url += "&lang=" + encodeURIComponent(pageLanguage);
    }
    trendingController = new AbortController();
    fetch(url, { signal: trendingController.signal, headers: { "Accept": "application/json" } })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(function (payload) {
        trendingPending = false;
        trendingCache = payload && Array.isArray(payload.data) ? payload.data : [];
        if (isOpen() && resultsSection && resultsSection.hidden) renderTrendingState();
      })
      .catch(function (error) {
        trendingPending = false;
        if (error && error.name === "AbortError") return;
        if (!trendingList) return;
        clearNode(trendingList);
        trendingList.appendChild(makeMessageRow(messages.error));
        setStatus(messages.error);
      });
  }

  // -- live search ----------------------------------------------------------

  function showIdle() {
    if (shortcuts) shortcuts.hidden = false;
    if (trendingSection) trendingSection.hidden = false;
    if (resultsSection) resultsSection.hidden = true;
    if (resultsList) clearNode(resultsList);
    setStatus("");
    loadTrending();
  }

  function showResultsShell() {
    if (shortcuts) shortcuts.hidden = true;
    if (trendingSection) trendingSection.hidden = true;
    if (resultsSection) resultsSection.hidden = false;
  }

  function showSearchLoading() {
    showResultsShell();
    clearNode(resultsList);
    resultsList.appendChild(makeMessageRow(messages.loading, "atlas-search-row--loading"));
    resetActive();
    setStatus(messages.loading);
  }

  function renderResults(items) {
    showResultsShell();
    clearNode(resultsList);
    if (!items.length) {
      resultsList.appendChild(makeMessageRow(messages.noResults));
      setStatus(messages.noResults);
    } else {
      items.forEach(function (item) { resultsList.appendChild(makeRow(item)); });
      setStatus("");
    }
    resetActive();
    refreshOptions();
  }

  function showSearchError() {
    showResultsShell();
    clearNode(resultsList);
    resultsList.appendChild(makeMessageRow(messages.error));
    setStatus(messages.error);
    resetActive();
  }

  function runSearch(query) {
    if (searchController) searchController.abort();
    searchController = new AbortController();
    var seq = ++requestSeq;
    showSearchLoading();
    var url = apiUrl + (apiUrl.indexOf("?") === -1 ? "?" : "&") + "q=" + encodeURIComponent(query);
    if (pageLanguage) {
      url += "&lang=" + encodeURIComponent(pageLanguage);
    }
    fetch(url, { signal: searchController.signal, headers: { "Accept": "application/json" } })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(function (payload) {
        if (seq !== requestSeq) return;
        var data = payload && Array.isArray(payload.data) ? payload.data : [];
        renderResults(data);
      })
      .catch(function (error) {
        if (error && error.name === "AbortError") return;
        if (seq !== requestSeq) return;
        showSearchError();
      });
  }

  function startSearch() {
    var value = input.value.trim();
    window.clearTimeout(debounceTimer);
    if (value.length < MIN_CHARS) {
      if (searchController) { searchController.abort(); searchController = null; }
      requestSeq += 1;
      openPanel();
      showIdle();
      return;
    }
    openPanel();
    showSearchLoading();
    debounceTimer = window.setTimeout(function () { runSearch(value); }, DEBOUNCE_MS);
  }

  input.addEventListener("focus", function () {
    openPanel();
    if (input.value.trim().length < MIN_CHARS) showIdle();
    else startSearch();
  });

  input.addEventListener("click", function () {
    if (!isOpen()) {
      openPanel();
      if (input.value.trim().length < MIN_CHARS) showIdle();
      else startSearch();
    }
  });

  input.addEventListener("input", startSearch);

  input.addEventListener("keydown", function (event) {
    var key = event.key;
    if (key === "ArrowDown") {
      event.preventDefault();
      if (!isOpen()) {
        openPanel();
        if (input.value.trim().length < MIN_CHARS) showIdle();
        else startSearch();
      }
      moveActive(1);
    } else if (key === "ArrowUp") {
      if (!isOpen()) return;
      event.preventDefault();
      moveActive(-1);
    } else if (key === "Escape") {
      if (isOpen()) {
        event.preventDefault();
        closePanel();
        setStatus("");
      }
    }
    // Enter is deliberately not intercepted: the form submits the full search.
  });

  document.addEventListener("click", function (event) {
    if (!root.contains(event.target)) closePanel();
  });
})();

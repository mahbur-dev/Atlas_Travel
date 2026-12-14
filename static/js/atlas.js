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
      hotel: root.getAttribute("data-kind-hotel")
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

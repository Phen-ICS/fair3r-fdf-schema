// SPDX-FileCopyrightText: 2026 CNRS
// SPDX-License-Identifier: CECILL-B
(function () {
  "use strict";

  // Mobile menu
  var menu = document.getElementById("menu");
  if (menu) {
    menu.addEventListener("click", function () {
      document.getElementById("sidebar").classList.toggle("open");
    });
  }

  // Copy button on code blocks
  document.querySelectorAll("pre").forEach(function (pre) {
    var button = document.createElement("button");
    button.className = "copy";
    button.type = "button";
    button.textContent = "Copy";
    button.addEventListener("click", function () {
      var code = pre.querySelector("code");
      navigator.clipboard.writeText((code || pre).innerText).then(function () {
        button.textContent = "Copied";
        setTimeout(function () { button.textContent = "Copy"; }, 1200);
      });
    });
    pre.appendChild(button);
  });

  document.querySelectorAll("[data-diagram]").forEach(function (root) {
    if (!root.closest("dialog")) { initDiagram(root); }
  });

  // Home: the miniature opens the diagram in a modal (set up on first opening, once it has a size)
  var opener = document.querySelector("[data-open-diagram]");
  var modal = document.getElementById("dgm-modal");
  if (opener && modal && modal.showModal) {
    var viewer = modal.querySelector("[data-diagram]");
    var ready = false;
    opener.addEventListener("click", function () {
      modal.showModal();
      if (ready) { viewer.refit(); } else { initDiagram(viewer); ready = true; }
    });
    modal.addEventListener("click", function (e) { if (e.target === modal) { modal.close(); } });
    modal.querySelector("[data-close]").addEventListener("click", function () { modal.close(); });
  } else if (opener) {
    opener.addEventListener("click", function () { window.location.href = "diagram.html"; });
  }

  // Hovering a section or a source of the overview dims everything not linked to it.
  function highlight(svg) {
    var nodes = Array.prototype.slice.call(svg.querySelectorAll(".dgm-node"));
    var edges = Array.prototype.slice.call(svg.querySelectorAll(".dgm-edge"));
    if (!edges.length) { return; }
    nodes.forEach(function (node) {
      node.addEventListener("mouseenter", function () {
        var id = node.getAttribute("data-id");
        var linked = {};
        linked[id] = true;
        edges.forEach(function (edge) {
          var hot = edge.getAttribute("data-from") === id || edge.getAttribute("data-to") === id;
          edge.classList.toggle("hot", hot);
          edge.classList.toggle("dim", !hot);
          if (hot) { linked[edge.getAttribute("data-from")] = true; linked[edge.getAttribute("data-to")] = true; }
        });
        nodes.forEach(function (other) { other.classList.toggle("dim", !linked[other.getAttribute("data-id")]); });
      });
      node.addEventListener("mouseleave", function () {
        edges.forEach(function (edge) { edge.classList.remove("hot", "dim"); });
        nodes.forEach(function (other) { other.classList.remove("dim"); });
      });
    });
  }

  // A diagram with tabs, zoom, drag and full screen.
  function initDiagram(root) {
    var views = Array.prototype.slice.call(root.querySelectorAll(".dgm-view"));
    var state = {};
    var current = views[0];

    function apply(view) {
      var st = state[view.dataset.name];
      if (!st) { return; }
      st.stage.style.transform = "translate(" + st.x + "px," + st.y + "px) scale(" + st.scale + ")";
    }
    function fit(view) {
      var st = state[view.dataset.name];
      if (!st) { return; }
      var w = view.clientWidth, h = view.clientHeight;
      if (view.dataset.fit === "width") {
        st.scale = Math.min(w / st.w, 1.2);
        st.x = (w - st.w * st.scale) / 2;
        st.y = 0;
      } else {
        st.scale = Math.min(w / st.w, h / st.h, 1.4);
        st.x = (w - st.w * st.scale) / 2;
        st.y = (h - st.h * st.scale) / 2;
      }
      apply(view);
    }
    function zoom(view, factor, cx, cy) {
      var st = state[view.dataset.name];
      if (!st) { return; }
      var next = Math.max(0.1, Math.min(4, st.scale * factor));
      cx = cx === undefined ? view.clientWidth / 2 : cx;
      cy = cy === undefined ? view.clientHeight / 2 : cy;
      st.x = cx - (cx - st.x) * (next / st.scale);
      st.y = cy - (cy - st.y) * (next / st.scale);
      st.scale = next;
      apply(view);
    }

    views.forEach(function (view, i) {
      var stage = view.querySelector(".dgm-stage");
      function ready() {
        var svg = stage.querySelector("svg");
        var box = svg.viewBox.baseVal;
        svg.removeAttribute("style");
        svg.setAttribute("width", box.width);
        svg.setAttribute("height", box.height);
        state[view.dataset.name] = { stage: stage, w: box.width, h: box.height, scale: 1, x: 0, y: 0 };
        highlight(svg);
        if (view === current) { fit(view); }
      }
      ready();

      // drag to move, Ctrl + wheel to zoom
      var drag = null;
      view.addEventListener("pointerdown", function (e) {
        var st = state[view.dataset.name];
        if (!st || e.button !== 0) { return; }
        drag = { x: e.clientX - st.x, y: e.clientY - st.y };
        view.setPointerCapture(e.pointerId);
        view.classList.add("grab");
      });
      view.addEventListener("pointermove", function (e) {
        if (!drag) { return; }
        var st = state[view.dataset.name];
        st.x = e.clientX - drag.x;
        st.y = e.clientY - drag.y;
        apply(view);
      });
      function end() { drag = null; view.classList.remove("grab"); }
      view.addEventListener("pointerup", end);
      view.addEventListener("pointercancel", end);
      view.addEventListener("wheel", function (e) {
        if (!e.ctrlKey && !document.fullscreenElement) { return; }
        e.preventDefault();
        var rect = view.getBoundingClientRect();
        zoom(view, e.deltaY < 0 ? 1.12 : 1 / 1.12, e.clientX - rect.left, e.clientY - rect.top);
      }, { passive: false });
    });

    root.querySelectorAll("[data-act]").forEach(function (button) {
      button.addEventListener("click", function () {
        var act = button.dataset.act;
        if (act === "in") { zoom(current, 1.25); }
        if (act === "out") { zoom(current, 1 / 1.25); }
        if (act === "fit") { fit(current); }
        if (act === "full") {
          if (document.fullscreenElement) { document.exitFullscreen(); }
          else if (root.requestFullscreen) { root.requestFullscreen(); }
        }
      });
    });
    root.refit = function () { fit(current); };
    document.addEventListener("fullscreenchange", function () {
      var full = document.fullscreenElement === root;
      var button = root.querySelector('[data-act="full"]');
      if (button) { button.textContent = full ? "✕ Exit full screen" : "⛶ Full screen"; }
      setTimeout(function () { fit(current); }, 60);
    });
  }

  // Highlight the section being read in "On this page"
  var links = Array.prototype.slice.call(document.querySelectorAll(".toc a"));
  if (links.length && "IntersectionObserver" in window) {
    var byId = {};
    links.forEach(function (a) { byId[a.getAttribute("href").slice(1)] = a; });
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting && byId[entry.target.id]) {
          links.forEach(function (a) { a.classList.remove("on"); });
          byId[entry.target.id].classList.add("on");
        }
      });
    }, { rootMargin: "-90px 0px -70% 0px" });
    Object.keys(byId).forEach(function (id) {
      var heading = document.getElementById(id);
      if (heading) { observer.observe(heading); }
    });
  }

  // Search: every word must appear; a title match ranks first
  var input = document.getElementById("q");
  var box = document.getElementById("results");
  var index = null;
  function load() {
    if (index) { return Promise.resolve(index); }
    return fetch("search-index.json").then(function (r) { return r.json(); }).then(function (data) {
      index = data;
      return data;
    });
  }
  function escapeHtml(text) {
    return text.replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function search(query) {
    var words = query.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) { return []; }
    return index.map(function (page) {
      var title = page.t.toLowerCase();
      var text = page.x.toLowerCase();
      var score = 0;
      for (var i = 0; i < words.length; i++) {
        var inTitle = title.indexOf(words[i]) !== -1;
        var inText = text.indexOf(words[i]) !== -1;
        if (!inTitle && !inText) { return null; }
        score += (inTitle ? 10 : 0) + (inText ? 1 : 0);
      }
      var at = text.indexOf(words[0]);
      var snippet = at === -1 ? "" : (at > 40 ? "…" : "") + page.x.slice(Math.max(0, at - 40), at + 90) + "…";
      return { page: page, score: score, snippet: snippet };
    }).filter(Boolean).sort(function (a, b) { return b.score - a.score; }).slice(0, 8);
  }
  function show(found) {
    if (!found) { box.hidden = true; return; }
    box.innerHTML = found.length
      ? found.map(function (hit) {
          return '<a href="' + hit.page.u + '"><b>' + escapeHtml(hit.page.t) + "</b>" +
            "<small>" + escapeHtml(hit.page.g) + (hit.snippet ? " · " + escapeHtml(hit.snippet) : "") + "</small></a>";
        }).join("")
      : '<div class="none">Nothing found.</div>';
    box.hidden = false;
  }
  if (input) {
    input.addEventListener("input", function () {
      var query = input.value.trim();
      if (query.length < 2) { show(null); return; }
      load().then(function () { show(search(query)); });
    });
    input.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { show(null); input.blur(); }
      if (e.key === "Enter") {
        var first = box.querySelector("a");
        if (first) { window.location.href = first.getAttribute("href"); }
      }
    });
    document.addEventListener("click", function (e) {
      if (!box.contains(e.target) && e.target !== input) { show(null); }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "/" && document.activeElement !== input && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
        e.preventDefault();
        input.focus();
      }
    });
  }
})();

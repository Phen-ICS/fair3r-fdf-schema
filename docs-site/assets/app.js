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

  // Hovering a section, a field or a source dims everything not linked to it.
  function highlight(svg) {
    var nodes = Array.prototype.slice.call(svg.querySelectorAll(".dgm-node, .dgm-row"));
    var edges = Array.prototype.slice.call(svg.querySelectorAll(".dgm-edge"));
    if (!edges.length) { return; }
    var ids = edges.map(function (edge) {
      return (edge.getAttribute("data-ids") || "").split(/\s+/).filter(Boolean);
    });
    function over(id) {
      var linked = {};
      linked[id] = true;
      // hovering a field: its section, and the fields next to it, stay readable
      var section = id.split("/")[0];
      linked[section] = true;
      edges.forEach(function (edge, i) {
        var hot = ids[i].indexOf(id) !== -1;
        edge.classList.toggle("hot", hot);
        edge.classList.toggle("dim", !hot);
        if (hot) { ids[i].forEach(function (x) { linked[x] = true; }); }
      });
      nodes.forEach(function (node) {
        var own = node.getAttribute("data-id");
        node.classList.toggle("dim", !linked[own] && own.indexOf(section + "/") !== 0);
      });
    }
    function clear() {
      edges.forEach(function (edge) { edge.classList.remove("hot", "dim"); });
      nodes.forEach(function (node) { node.classList.remove("dim"); });
    }
    nodes.forEach(function (node) {
      var id = node.getAttribute("data-id");
      node.addEventListener("mouseenter", function () { over(id); });
      node.addEventListener("mouseleave", function () {
        // leaving a field row, still inside its section: the section's links come back
        if (id.indexOf("/") !== -1) { over(id.split("/")[0]); } else { clear(); }
      });
    });
  }

  // The diagram: unfold a section for its fields, show the URLs of a source, zoom, drag, full screen.
  function initDiagram(root) {
    var view = root.querySelector(".dgm-view");
    var stage = view.querySelector(".dgm-stage");
    var dataElement = document.getElementById("dgm-data");
    var data = dataElement && window.fdfDiagram ? JSON.parse(dataElement.textContent) : null;
    var state = { open: {}, urls: false, pinned: {} };
    var st = { w: 0, h: 0, scale: 1, x: 0, y: 0 };

    function apply() {
      stage.style.transform = "translate(" + st.x + "px," + st.y + "px) scale(" + st.scale + ")";
    }
    function fit() {
      var w = view.clientWidth, h = view.clientHeight;
      st.scale = Math.min(w / st.w, h / st.h, 1.4);
      if (st.scale < 0.55) {
        // a long diagram (sections unfolded): fit the width and scroll down instead of shrinking it
        st.scale = Math.min(w / st.w, 1.2);
        st.x = (w - st.w * st.scale) / 2;
        st.y = 10;
      } else {
        st.x = (w - st.w * st.scale) / 2;
        st.y = (h - st.h * st.scale) / 2;
      }
      apply();
    }
    function zoom(factor, cx, cy) {
      var next = Math.max(0.1, Math.min(4, st.scale * factor));
      cx = cx === undefined ? view.clientWidth / 2 : cx;
      cy = cy === undefined ? view.clientHeight / 2 : cy;
      st.x = cx - (cx - st.x) * (next / st.scale);
      st.y = cy - (cy - st.y) * (next / st.scale);
      st.scale = next;
      apply();
    }
    // draw from the data (the page ships a static drawing as a fallback)
    function draw(refit) {
      var svg;
      if (data) {
        var out = window.fdfDiagram.render(data, state);
        stage.innerHTML = out.svg;
        svg = stage.querySelector("svg");
        st.w = out.width;
        st.h = out.height;
      } else {
        svg = stage.querySelector("svg");
        var box = svg.viewBox.baseVal;
        st.w = box.width;
        st.h = box.height;
      }
      svg.removeAttribute("style");
      svg.setAttribute("width", st.w);
      svg.setAttribute("height", st.h);
      highlight(svg);
      if (refit) { fit(); } else { apply(); }
    }
    draw(true);

    // click: a section unfolds, a source shows its URLs
    stage.addEventListener("click", function (e) {
      if (!data || e.target.closest("a")) { return; }
      var source = e.target.closest(".dgm-source");
      var section = e.target.closest(".dgm-section");
      if (source) {
        var tag = source.getAttribute("data-source");
        state.pinned[tag] = !state.pinned[tag];
        draw(false);
      } else if (section && !e.target.closest(".dgm-row")) {
        var id = section.getAttribute("data-section");
        state.open[id] = !state.open[id];
        draw(false);
      }
    });

    // drag to move (a click that does not move still reaches the diagram), Ctrl + wheel to zoom
    var press = null, dragging = false;
    view.addEventListener("pointerdown", function (e) {
      if (e.button !== 0) { return; }
      press = { x: e.clientX, y: e.clientY, ox: st.x, oy: st.y, id: e.pointerId };
      dragging = false;
    });
    view.addEventListener("pointermove", function (e) {
      if (!press) { return; }
      var dx = e.clientX - press.x, dy = e.clientY - press.y;
      if (!dragging && Math.abs(dx) + Math.abs(dy) > 5) {
        dragging = true;
        view.setPointerCapture(press.id);
        view.classList.add("grab");
      }
      if (dragging) {
        st.x = press.ox + dx;
        st.y = press.oy + dy;
        apply();
      }
    });
    function end() { press = null; view.classList.remove("grab"); }
    view.addEventListener("pointerup", end);
    view.addEventListener("pointercancel", end);
    view.addEventListener("wheel", function (e) {
      if (!e.ctrlKey && !document.fullscreenElement) { return; }
      e.preventDefault();
      var rect = view.getBoundingClientRect();
      zoom(e.deltaY < 0 ? 1.12 : 1 / 1.12, e.clientX - rect.left, e.clientY - rect.top);
    }, { passive: false });

    root.querySelectorAll("[data-act]").forEach(function (button) {
      button.addEventListener("click", function () {
        var act = button.dataset.act;
        if (act === "in") { zoom(1.25); }
        if (act === "out") { zoom(1 / 1.25); }
        if (act === "fit") { fit(); }
        if (act === "expand" && data) {
          data.sections.forEach(function (sec) { state.open[sec.id] = true; });
          draw(true);
        }
        if (act === "collapse" && data) { state.open = {}; state.pinned = {}; draw(true); }
        if (act === "urls" && data) {
          state.urls = !state.urls;
          button.setAttribute("aria-pressed", String(state.urls));
          draw(false);
        }
        if (act === "full") {
          if (document.fullscreenElement) { document.exitFullscreen(); }
          else if (root.requestFullscreen) { root.requestFullscreen(); }
        }
      });
    });
    root.refit = fit;
    document.addEventListener("fullscreenchange", function () {
      var full = document.fullscreenElement === root;
      var button = root.querySelector('[data-act="full"]');
      if (button) { button.textContent = full ? "✕ Exit full screen" : "⛶ Full screen"; }
      setTimeout(fit, 60);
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

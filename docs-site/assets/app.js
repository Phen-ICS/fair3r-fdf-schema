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
  document.querySelectorAll("pre:not(.mermaid)").forEach(function (pre) {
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

  // Mermaid diagram (only the pages that load it)
  if (window.mermaid) {
    window.mermaid.initialize({ startOnLoad: true, securityLevel: "strict", flowchart: { useMaxWidth: false } });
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

// SPDX-FileCopyrightText: 2026 CNRS
// SPDX-License-Identifier: CECILL-B
// Draws the schema diagram as an SVG string: sections on the left (each can unfold its fields), the
// data sources they search on the right (each can show its URLs), one curve per link.
// No DOM here, so it can be tested with node.
(function (root) {
  "use strict";

  var HEAD = 46, ROW = 22, GAP = 12, LEFT_W = 300, INDENT = 34, SRC_X = LEFT_W + 290, PAD = 20;
  var SRC_PITCH = 34, URL_LINE = 14;

  function esc(value) {
    return String(value).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function clip(text, max) {
    return text.length > max ? text.slice(0, max - 1) + "…" : text;
  }

  // state: { open: {sectionId: true}, urls: bool, pinned: {tag: true} }
  function render(data, state) {
    var sections = [], anchors = {}, y = 0;

    data.sections.forEach(function (sec) {
      var open = !!state.open[sec.id];
      var node = { sec: sec, open: open, x: sec.parent ? INDENT : 0, y: y, rows: {} };
      node.h = HEAD + (open ? sec.fields.length * ROW + 10 : 0);
      if (open) {
        sec.fields.forEach(function (field, i) {
          var cy = y + HEAD + 4 + i * ROW + ROW / 2;
          node.rows[field.id] = cy;
          field.sources.forEach(function (tag) {
            (anchors[tag] = anchors[tag] || []).push({ sec: sec.id, field: sec.id + "/" + field.id, y: cy });
          });
        });
      } else {
        var seen = {};
        sec.fields.forEach(function (field) {
          field.sources.forEach(function (tag) {
            if (seen[tag]) { return; }
            seen[tag] = true;
            (anchors[tag] = anchors[tag] || []).push({ sec: sec.id, field: null, y: y + HEAD / 2 });
          });
        });
      }
      sections.push(node);
      y += node.h + GAP;
    });
    var sectionsH = Math.max(0, y - GAP);

    // sources, ordered by where their links start; a pinned one (or all, with "URLs") lists its URLs
    var tags = Object.keys(anchors).sort(function (a, b) {
      var ya = mean(anchors[a]), yb = mean(anchors[b]);
      return ya - yb || (a < b ? -1 : 1);
    });
    function mean(list) {
      return list.reduce(function (sum, a) { return sum + a.y; }, 0) / list.length;
    }
    function showsUrls(tag) { return state.urls || !!state.pinned[tag]; }
    function urlsOf(tag) { return (data.sources[tag] && data.sources[tag].urls) || []; }
    var cursor = 0, sources = {};
    tags.forEach(function (tag) {
      var extra = showsUrls(tag) ? urlsOf(tag).length * URL_LINE + 4 : 0;
      sources[tag] = { y: cursor + SRC_PITCH / 2, extra: extra };
      cursor += SRC_PITCH + extra;
    });
    var sourcesH = cursor;
    var total = Math.max(sectionsH, sourcesH);
    var shift = (total - sourcesH) / 2;
    tags.forEach(function (tag) { sources[tag].y += shift; });

    var urlChars = 0;
    tags.forEach(function (tag) {
      if (showsUrls(tag)) { urlChars = Math.max(urlChars, Math.max.apply(null, urlsOf(tag).map(function (u) { return u.length; }).concat([0]))); }
    });
    var width = SRC_X + Math.max(190, 24 + urlChars * 6.1);

    var out = [];
    out.push('<svg xmlns="http://www.w3.org/2000/svg" class="dgm-svg" viewBox="0 0 ' + (width + 2 * PAD) + " " + (total + 2 * PAD) +
      '" width="' + (width + 2 * PAD) + '" height="' + (total + 2 * PAD) + '" font-family="Helvetica Neue, Helvetica, Arial, sans-serif">');
    out.push('<defs><marker id="dgm-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">' +
      '<path d="M0 0 L8 4 L0 8 z" fill="#9aa5b1"/></marker></defs><g transform="translate(' + PAD + " " + PAD + ')">');

    // curves
    out.push('<g class="dgm-edges">');
    tags.forEach(function (tag) {
      anchors[tag].forEach(function (a) {
        var x1 = LEFT_W, y1 = a.y, x2 = SRC_X, y2 = sources[tag].y;
        out.push('<path class="dgm-edge" data-ids="' + esc(a.sec + " " + (a.field || "") + " " + tag) + '" fill="none" d="M' + x1 + " " + y1 +
          " C" + (x1 + 110) + " " + y1 + " " + (x2 - 110) + " " + y2 + " " + x2 + " " + y2 + '"/>');
      });
    });
    out.push("</g>");

    // "opens with" rails, and field dependencies drawn inside the unfolded sections
    out.push('<g class="dgm-rails">');
    var byId = {};
    sections.forEach(function (n) { byId[n.sec.id] = n; });
    var parents = {};
    sections.forEach(function (n) { if (n.sec.parent) { (parents[n.sec.parent] = parents[n.sec.parent] || []).push(n); } });
    Object.keys(parents).forEach(function (pid) {
      var parent = byId[pid], kids = parents[pid];
      var cy = function (n) { return n.y + HEAD / 2; };
      out.push('<path d="M14 ' + (parent.y + parent.h) + " V" + cy(kids[kids.length - 1]) + '"/>');
      kids.forEach(function (kid) { out.push('<path d="M14 ' + cy(kid) + " H" + INDENT + '"/>'); });
    });
    sections.forEach(function (n) {
      if (!n.open) { return; }
      n.sec.fields.forEach(function (field) {
        var from = field.needs && n.rows[field.needs], to = n.rows[field.id];
        if (from === undefined || to === undefined) { return; }
        var x = n.x + 11;
        out.push('<path class="dep" marker-end="url(#dgm-arrow)" d="M' + x + " " + from + " C" + (x - 6) + " " + from + " " + (x - 6) + " " + to + " " + (x + 1) + " " + to + '"/>');
      });
    });
    out.push("</g>");

    // sections
    sections.forEach(function (n) {
      var sec = n.sec, w = LEFT_W - n.x;
      out.push('<g class="dgm-node dgm-section" data-id="' + esc(sec.id) + '" data-section="' + esc(sec.id) + '">');
      out.push('<rect x="' + n.x + '" y="' + n.y + '" width="' + w + '" height="' + n.h + '" rx="8" fill="#fff" stroke="#d8dee4"/>');
      out.push('<rect x="' + n.x + '" y="' + n.y + '" width="6" height="' + n.h + '" rx="3" fill="' + esc(sec.accent) + '"/>');
      out.push('<text x="' + (n.x + 18) + '" y="' + (n.y + 20) + '" font-size="13" font-weight="700" fill="#1f2933">' + esc((sec.icon + " " + sec.title).trim()) + "</text>");
      var note = sec.fields.length + " field" + (sec.fields.length === 1 ? "" : "s") + (sec.opens ? " · " + sec.opens : "");
      out.push('<text x="' + (n.x + 18) + '" y="' + (n.y + 36) + '" font-size="11" fill="#6b7785">' + esc(note) + "</text>");
      out.push('<text class="dgm-chev" x="' + (LEFT_W - 16) + '" y="' + (n.y + 27) + '" font-size="13" text-anchor="middle" fill="#6b7785">' + (n.open ? "▾" : "▸") + "</text>");
      if (n.open) {
        out.push('<line x1="' + (n.x + 12) + '" x2="' + (LEFT_W - 12) + '" y1="' + (n.y + HEAD - 1) + '" y2="' + (n.y + HEAD - 1) + '" stroke="#eef1f4"/>');
        sec.fields.forEach(function (field) {
          var cy = n.rows[field.id];
          var tip = field.id + " · " + field.type + (field.needs ? " · needs " + field.needs : "") + (field.required ? " · required" : "");
          out.push('<g class="dgm-row" data-id="' + esc(sec.id + "/" + field.id) + '"><title>' + esc(tip) + "</title>" +
            '<rect x="' + (n.x + 16) + '" y="' + (cy - ROW / 2 + 1) + '" width="' + (w - 26) + '" height="' + (ROW - 2) + '" rx="4" fill="transparent"/>' +
            '<text x="' + (n.x + 24) + '" y="' + (cy + 4) + '" font-size="11.5" fill="#1f2933">' + esc(clip(field.label, Math.max(12, Math.floor((w - 56 - field.type.length * 5.6) / 6.2)))) + (field.required ? '<tspan fill="#d9534f"> *</tspan>' : "") + "</text>" +
            '<text x="' + (LEFT_W - 12) + '" y="' + (cy + 4) + '" font-size="9.5" text-anchor="end" fill="#8a95a3" font-family="ui-monospace, Menlo, Consolas, monospace">' + esc(field.type) + "</text></g>");
        });
      }
      out.push("</g>");
    });

    // sources
    tags.forEach(function (tag) {
      var info = data.sources[tag] || { colors: ["#eee", "#333"], urls: [] };
      var bg = info.colors[0], fg = info.colors[1], pw = 22 + 7.4 * tag.length, sy = sources[tag].y;
      var pinned = !!state.pinned[tag];
      out.push('<g class="dgm-node dgm-source' + (pinned ? " pinned" : "") + '" data-id="' + esc(tag) + '" data-source="' + esc(tag) + '">');
      out.push('<rect x="' + SRC_X + '" y="' + (sy - 12) + '" width="' + pw.toFixed(0) + '" height="24" rx="12" fill="' + bg + '" stroke="' + fg + '"' + (pinned ? ' stroke-width="2"' : "") + "/>");
      out.push('<text x="' + (SRC_X + pw / 2).toFixed(0) + '" y="' + (sy + 4) + '" font-size="12" font-weight="700" text-anchor="middle" fill="' + fg + '">' + esc(tag) + "</text>");
      if (showsUrls(tag)) {
        urlsOf(tag).forEach(function (url, i) {
          var ty = sy + 24 + i * URL_LINE;
          var label = '<text class="dgm-url" x="' + (SRC_X + 4) + '" y="' + ty + '" font-size="10" fill="#4b5968" font-family="ui-monospace, Menlo, Consolas, monospace">' + esc(url) + "</text>";
          out.push(url.indexOf("{") === -1 ? '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + label + "</a>" : label);
        });
      }
      out.push("</g>");
    });
    out.push("</g></svg>");
    return { svg: out.join(""), width: width + 2 * PAD, height: total + 2 * PAD };
  }

  var api = { render: render };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; }
  root.fdfDiagram = api;
})(typeof window !== "undefined" ? window : globalThis);

#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 CNRS
# SPDX-License-Identifier: CECILL-B
"""Build the documentation site (static HTML, no JavaScript framework).

The guide is README.md and docs/*.md, split into pages. The reference pages
(data sources, fields, organism presets) are generated from fdf_schema.json,
so they cannot drift from it.

Usage:
    python tools/build_docs.py                  # writes _site/
    python tools/build_docs.py --out public --root /path/to/the/repository
"""

from __future__ import annotations

import argparse
import html
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path
from string import Template

import markdown

THEME_DIR = (
    Path(__file__).resolve().parents[1] / "docs-site"
)  # the look, whatever --root is built
REPO_URL = "https://github.com/Phen-ICS/fair3r-fdf-schema"
FAIR3R_URL = "https://fair3r.fr"

# Sidebar groups of the guide (README level-2 sections). A section that is not listed
# lands in "More", so a new README section never breaks the build.
GUIDE_GROUPS = {
    "Getting started": ["Quick start", "How it works"],
    "Writing the schema": [
        "Reading the schema",
        "Field types reference",
        "Output mapping",
        "Display mapping",
        "Conditional visibility",
        "Repeatable sections",
        "Dynamic actions (`on_change`)",
        "API configuration",
        "Vocabularies",
        "Cross-reference catalog (`xref_catalog`)",
        "Practical changes",
        "Glossary of JSON keys",
    ],
    "Operate and contribute": [
        "Debugging checklist",
        "Best practices",
        "Supported organisms",
        "Pre-merge checklist",
        "Translations",
        "API health check",
        "Schema diagram",
        "Documentation site",
    ],
}

# The badge colors of the form (ckanext-fair3r fdf-form.js), so a source looks the same here.
PALETTE = [
    ("#e9f2ff", "#1f5aa6"),
    ("#eafbea", "#1a7a3c"),
    ("#fff4e5", "#b36b00"),
    ("#f3e8ff", "#6b21a8"),
    ("#ffe8ec", "#b3264d"),
    ("#e6f7f7", "#0f766e"),
    ("#f1f0e8", "#6b5d1f"),
]

SOURCE_GROUPS = [
    ("ebi.ac.uk/ols", "Ontologies (EBI OLS4)"),
    ("alliancegenome.org", "Genes, alleles and variants"),
    ("mousemine.org", "Genes, alleles and variants"),
    ("ensembl.org", "Genes, alleles and variants"),
    ("mygene.info", "Genes, alleles and variants"),
    ("ror.org", "Organizations and people"),
    ("orcid.org", "Organizations and people"),
]


def gh_slug(value: str, separator: str = "-") -> str:
    """GitHub's heading anchors, so the README's own #links keep working."""
    return re.sub(r"[^\w\- ]", "", value.lower()).replace(" ", separator)


def plain(title: str) -> str:
    return title.replace("`", "")


def esc(value) -> str:
    return html.escape(str(value), quote=True)


# --- markdown ---------------------------------------------------------------


def fenced_lines(lines):
    """(line, inside_a_code_fence) for each line."""
    inside = False
    for line in lines:
        if line.lstrip().startswith("```"):
            yield line, True
            inside = not inside
        else:
            yield line, inside


def split_readme(text: str):
    """(intro_lines, [(title, body_lines)]) split at the level-2 headings."""
    intro, sections = [], []
    for line, in_code in fenced_lines(text.splitlines()):
        if not in_code and line.startswith("## "):
            sections.append((line[3:].strip(), []))
        elif sections:
            sections[-1][1].append(line)
        else:
            intro.append(line)
    return intro, sections


def shift_headings(lines):
    """### becomes ##, #### becomes ###: the section's own title is the page title."""
    out = []
    for line, in_code in fenced_lines(lines):
        if not in_code and re.match(r"#{3,4} ", line):
            line = line[1:]
        out.append(line)
    return out


def render_markdown(text: str):
    md = markdown.Markdown(
        extensions=["fenced_code", "tables", "toc", "sane_lists", "attr_list"],
        extension_configs={"toc": {"slugify": gh_slug, "toc_depth": "2-3"}},
    )
    body = md.convert(text)
    return body, md.toc_tokens


def flatten_toc(tokens, out=None):
    out = [] if out is None else out
    for token in tokens:
        out.append((token["level"], token["id"], token["name"]))
        flatten_toc(token["children"], out)
    return out


# --- pages ------------------------------------------------------------------


class Page:
    def __init__(self, slug, title, group, body, toc=None, source="README.md"):
        self.slug = slug
        self.title = plain(title)
        self.group = group
        self.body = body
        self.toc = toc or []
        self.source = source

    @property
    def href(self):
        return f"{self.slug}.html"


def guide_pages(root: Path):
    readme = (root / "README.md").read_text(encoding="utf-8")
    intro, sections = split_readme(readme)
    group_of = {t: g for g, titles in GUIDE_GROUPS.items() for t in titles}
    pages, changelog = [], None
    iterator = iter(sections)
    for title, body in iterator:
        if title == "Changelog":
            # the dated entries are level-2 sections of their own, up to the credits
            lines = ["# Changelog", *body]
            for later_title, later_body in iterator:
                if later_title == "Authors & credits":
                    pages.append(("Authors & credits", later_body))
                    break
                lines += [f"## {later_title}", *later_body]
            changelog = "\n".join(lines[1:])
            continue
        pages.append((title, body))
    built = []
    for title, body in pages:
        html_body, tokens = render_markdown("\n".join(shift_headings(body)))
        group = (
            "Project" if title == "Authors & credits" else group_of.get(title, "More")
        )
        built.append(
            Page(gh_slug(plain(title)), title, group, html_body, flatten_toc(tokens))
        )
    if changelog:
        html_body, tokens = render_markdown(changelog)
        built.append(
            Page("changelog", "Changelog", "Project", html_body, flatten_toc(tokens))
        )
    return "\n".join(intro), built


def doc_pages(root: Path):
    wanted = {
        "release-contract.md": ("release-contract", "Release contract", "Project"),
    }
    pages = []
    for name, (slug, title, group) in wanted.items():
        path = root / "docs" / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"\A# .*\n", "", text)  # the page title replaces the file's own
        body, tokens = render_markdown(text)
        pages.append(
            Page(slug, title, group, body, flatten_toc(tokens), f"docs/{name}")
        )
    return pages


# --- reference pages, generated from the schema -------------------------------


def tag_color(tag: str, schema: dict):
    legacy = {e.get("label") for e in (schema.get("xref_catalog") or {}).values()}
    for preset in (
        (schema.get("vocabularies") or {}).get("organism_presets", {}).get("items", [])
    ):
        legacy.add(preset.get("allele_source_label"))
    if tag in legacy:
        return PALETTE[0]
    h = 0
    for ch in tag:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    h = h - (1 << 32) if h >= 1 << 31 else h
    return PALETTE[1 + abs(h) % (len(PALETTE) - 1)]


def chip(tag: str, schema: dict, href: str | None = None) -> str:
    bg, fg = tag_color(tag, schema)
    style = f"background:{bg};color:{fg};border-color:{fg}55"
    inner = esc(tag)
    if href:
        return f'<a class="chip" style="{style}" href="{esc(href)}">{inner}</a>'
    return f'<span class="chip" style="{style}">{inner}</span>'


def api_tag(api: dict) -> str:
    ontology = (api.get("extra_params") or {}).get("ontology")
    if api.get("source_tag"):
        return api["source_tag"]
    return str(ontology).split(",")[0].upper() if ontology else api.get("label", "")


def walk_fields(fields):
    for field in fields or []:
        if isinstance(field, dict) and "id" in field and "type" in field:
            yield field
            yield from walk_fields(field.get("fields"))


def field_api_keys(field: dict):
    keys = []
    for key in (field.get("api"), field.get("search_api")):
        if key:
            keys.append(key)
    keys += list((field.get("api_by_taxon") or {}).values())
    for fallback in (field.get("api_fallback") or {}).values():
        keys += fallback
    return list(dict.fromkeys(keys))


def used_by(schema: dict):
    found: dict[str, list] = {}
    for section in schema["sections"]:
        for field in walk_fields(section.get("fields")):
            for key in field_api_keys(field):
                found.setdefault(key, []).append((section, field))
    return found


def field_anchor(section, field):
    return f"{section['id']}-{field['id']}"


def sources_page(schema: dict) -> Page:
    usage = used_by(schema)
    groups: dict[str, list] = {}
    for key, api in schema["apis"].items():
        group = next(
            (g for needle, g in SOURCE_GROUPS if needle in api.get("url", "")), "Other"
        )
        groups.setdefault(group, []).append((key, api))
    parts = [
        (
            "<p>Every external service a field can search, as declared in the <code>apis</code> block "
            "of <code>fdf_schema.json</code> (this page is generated from it). The badge is the one "
            "shown next to a result and in the title of the field in the form.</p>"
        )
    ]
    toc = []
    for group in sorted(groups):
        gid = gh_slug(group)
        toc.append((2, gid, group))
        parts.append(f'<h2 id="{gid}">{esc(group)}</h2>')
        for key, api in sorted(groups[group]):
            toc.append((3, key, api.get("label", key)))
            parts.append(source_card(key, api, usage.get(key, []), schema))
    return Page(
        "sources", "Data sources", "Reference", "\n".join(parts), toc, "fdf_schema.json"
    )


def source_card(key, api, used, schema) -> str:
    rows = []

    def row(name, value):
        rows.append(f"<dt>{name}</dt><dd>{value}</dd>")

    row(
        "Endpoint",
        f"<code>{esc(api.get('method', 'GET'))} {esc(api.get('url', ''))}</code>",
    )
    query = []
    if api.get("query_param"):
        query.append(f"typed text → <code>{esc(api['query_param'])}</code>")
    fixed = api.get("extra_params") or {}
    if fixed:
        query.append(
            "fixed: "
            + " ".join(f"<code>{esc(k)}={esc(v)}</code>" for k, v in fixed.items())
        )
    if query:
        row("Query", "; ".join(query))
    if api.get("depends_on"):
        row("Needs", f"field <code>{esc(api['depends_on'])}</code> filled first")
    results = []
    if api.get("result_path") is not None:
        results.append(f"list at <code>{esc(api['result_path'] or '(root)')}</code>")
    if api.get("result_limit"):
        results.append(f"first {esc(api['result_limit'])} shown")
    mapper = api.get("mapper") or {}
    if mapper.get("strategy"):
        results.append(f"mapper <code>{esc(mapper['strategy'])}</code>")
    if mapper.get("scheme"):
        results.append(f"scheme <code>{esc(mapper['scheme'])}</code>")
    if results:
        row("Results", "; ".join(results))
    if used:
        links = ", ".join(
            f'<a href="fields.html#{esc(field_anchor(s, f))}">{esc(plain(f.get("label") or f["id"]))}</a>'
            for s, f in used
        )
        row("Used by", links)
    warning = ""
    declaration = api.get("deprecated")
    if declaration:
        replaced = declaration.get("replaced_by")
        target = (
            f' Replaced by <a href="#{esc(replaced)}"><code>{esc(replaced)}</code></a>.'
            if replaced
            else ""
        )
        warning = (
            f'<p class="notice">Deprecated since {esc(declaration.get("since", "?"))}.{target} '
            f"{esc(declaration.get('reason', ''))}</p>"
        )
    tag = api_tag(api)
    badge = chip(tag, schema) if tag else ""
    mapper_json = (
        esc(json.dumps(mapper, indent=2, ensure_ascii=False)) if mapper else ""
    )
    details = (
        f"<details><summary>Mapper</summary><pre><code>{mapper_json}</code></pre></details>"
        if mapper
        else ""
    )
    return (
        f'<section class="source" id="{esc(key)}"><header><h3>{esc(api.get("label", key))}</h3>'
        f"{badge}<code class='key'>{esc(key)}</code></header>{warning}<dl>{''.join(rows)}</dl>{details}</section>"
    )


def fields_page(schema: dict) -> Page:
    parts = [
        (
            "<p>Every field of the form, by section, generated from <code>sections</code> in "
            "<code>fdf_schema.json</code>. A search field shows the sources it queries; "
            "when they depend on the organism, one badge per organism rule is listed.</p>"
        )
    ]
    toc = []
    for section in schema["sections"]:
        toc.append((2, section["id"], plain(section.get("title", section["id"]))))
        notes = []
        if section.get("repeatable"):
            notes.append("repeatable")
        if section.get("condition"):
            notes.append(
                "conditional: <code>"
                + esc(section["condition"].get("type", ""))
                + "</code>"
            )
        parts.append(
            f'<h2 id="{esc(section["id"])}">{esc(section.get("icon", ""))} {esc(section.get("title", section["id"]))}</h2>'
        )
        if notes:
            parts.append(f'<p class="muted">{" · ".join(notes)}</p>')
        rows = []
        for field in walk_fields(section.get("fields")):
            rows.append(field_row(section, field, schema))
        parts.append(
            '<table class="fields"><thead><tr><th>Field</th><th>Type</th><th>Sources</th>'
            f"<th>Help</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
        )
    return Page(
        "fields", "Fields", "Reference", "\n".join(parts), toc, "fdf_schema.json"
    )


def field_row(section, field, schema) -> str:
    chips, seen = [], set()
    for key in field_api_keys(field):
        api = schema["apis"].get(key)
        tag = api_tag(api) if api else ""
        if tag and tag not in seen:  # one badge per source, not one per organism rule
            seen.add(tag)
            chips.append(chip(tag, schema, f"sources.html#{key}"))
    if field.get("api_by_taxon"):
        chips.append(
            f'<br><small><a href="organisms.html#routing-{esc(field["id"])}">which one, by organism</a></small>'
        )
    required = (
        ' <span class="req" title="Required">*</span>' if field.get("required") else ""
    )
    label = esc(plain(field.get("label") or ""))
    help_text = field.get("help") or ""
    short = (
        help_text if len(help_text) <= 220 else help_text[:217].rsplit(" ", 1)[0] + "…"
    )
    return (
        f'<tr id="{esc(field_anchor(section, field))}"><td><strong>{label}</strong>{required}'
        f"<br><code>{esc(field['id'])}</code></td><td><code>{esc(field['type'])}</code></td>"
        f"<td>{' '.join(chips)}</td><td>{esc(short)}</td></tr>"
    )


def sections_page(schema: dict) -> Page:
    opens = opened_by(schema)
    titles = {s["id"]: plain(s.get("title", s["id"])) for s in schema["sections"]}
    rows = []
    for section in schema["sections"]:
        fields = list(walk_fields(section.get("fields")))
        tags = []
        for field in fields:
            for key in field_api_keys(field):
                api = schema["apis"].get(key)
                tag = api_tag(api) if api else ""
                if tag and tag not in [t for t, _ in tags]:
                    tags.append((tag, key))
        accent = (section.get("display_mapping") or {}).get("accent_color") or "#718096"
        if section["id"] in opens:
            parent = opens[section["id"]]["parent"]
            how = f'{esc(opens[section["id"]]["text"])} in <a href="#{esc(parent)}">{esc(titles[parent])}</a>'
        else:
            how = "always shown"
        notes = [how]
        if section.get("repeatable"):
            notes.append("repeatable")
        chips = " ".join(chip(tag, schema, f"sources.html#{key}") for tag, key in tags)
        rows.append(
            f'<tr id="{esc(section["id"])}" style="--accent-row:{esc(accent)}">'
            f'<td class="sec-name"><strong>{esc(section.get("icon", ""))} {esc(titles[section["id"]])}</strong>'
            f"<br><code>{esc(section['id'])}</code></td>"
            f"<td>{' · '.join(notes)}</td>"
            f'<td><a href="fields.html#{esc(section["id"])}">{len(fields)}</a></td>'
            f"<td>{chips}</td></tr>"
        )
    body = (
        "<p>The sections of the form, in order, from <code>sections</code> in "
        "<code>fdf_schema.json</code>. Each links to its fields; the badges are the sources "
        'its fields search (see <a href="sources.html">Data sources</a>).</p>'
        '<table class="fields sections"><thead><tr><th>Section</th><th>Shown</th><th>Fields</th>'
        f"<th>Sources</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )
    toc = [(2, s["id"], titles[s["id"]]) for s in schema["sections"]]
    return Page("sections", "Sections", "Reference", body, toc, "fdf_schema.json")


def organisms_page(schema: dict) -> Page:
    items = schema["vocabularies"]["organism_presets"]["items"]
    rows = []
    names = {}
    for item in items:
        names[str(item.get("taxon_id"))] = item.get("label", "")
        triggers = ", ".join(f"<code>{esc(t)}</code>" for t in item.get("triggers", []))
        rows.append(
            f"<tr><td><strong>{esc(item.get('display', item.get('label', '')))}</strong>"
            f"<br><em>{esc(item.get('label', ''))}</em></td><td><code>{esc(item.get('taxon_id', ''))}</code></td>"
            f"<td>{esc(item.get('allele_source_label', ''))}</td><td>{triggers}</td></tr>"
        )
    parts = [
        (
            "<p>The organisms offered as presets in the <em>Model Organism</em> field "
            "(<code>vocabularies.organism_presets</code>). The <em>triggers</em> list the fields "
            "and sections the organism opens; any other organism can still be searched in NCBITaxon "
            "through <em>Other</em>, and gets the triggers of the preset with the same taxon.</p>"
        ),
        (
            '<table class="fields"><thead><tr><th>Organism</th><th>Taxon</th><th>Allele source</th>'
            f"<th>Opens</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
        ),
    ]
    toc = []
    for section in schema["sections"]:
        for field in walk_fields(section.get("fields")):
            if field.get("api_by_taxon"):
                toc.append(
                    (
                        2,
                        f"routing-{field['id']}",
                        f"Sources of {plain(field.get('label') or field['id'])}",
                    )
                )
                parts.append(routing_table(field, names, schema))
    return Page(
        "organisms",
        "Organism presets",
        "Reference",
        "\n".join(parts),
        toc,
        "fdf_schema.json",
    )


def routing_table(field, names, schema) -> str:
    rows = []
    fallback = field.get("api_fallback") or {}
    for taxon, key in field["api_by_taxon"].items():
        keys = [key, *fallback.get(taxon, [])]
        cells = []
        for k in keys:
            api = schema["apis"].get(k)
            tag = api_tag(api) if api else ""
            cells.append(
                f'<a href="sources.html#{esc(k)}"><code>{esc(k)}</code></a>'
                + (f" {chip(tag, schema)}" if tag else "")
            )
        rows.append(
            f"<tr><td>{esc(names.get(taxon, ''))}</td><td><code>{esc(taxon)}</code></td>"
            f"<td>{'<br>'.join(cells)}</td></tr>"
        )
    return (
        f'<h2 id="routing-{esc(field["id"])}">Sources of {esc(plain(field.get("label") or field["id"]))}</h2>'
        "<p>Searched according to the chosen organism (<code>api_by_taxon</code>, then "
        "<code>api_fallback</code>); the sources of one organism are merged, the first one first.</p>"
        '<table class="fields"><thead><tr><th>Organism</th><th>Taxon</th><th>Sources</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


# --- diagram ----------------------------------------------------------------


def opened_by(schema: dict) -> dict:
    """{conditional section id: {"parent": the section holding the trigger, "text": how it opens}}."""
    owner = {
        f["id"]: s["id"]
        for s in schema["sections"]
        for f in walk_fields(s.get("fields"))
    }
    found = {}
    for section in schema["sections"]:
        condition = section.get("condition") or {}
        if (
            condition.get("type") == "checkbox_includes"
            and condition.get("field_id") in owner
        ):
            found[section["id"]] = {
                "parent": owner[condition["field_id"]],
                "text": f"opens with {condition.get('value', '')}",
            }
        elif condition.get("type") == "organism_trigger" and "organism_choice" in owner:
            found[section["id"]] = {
                "parent": owner["organism_choice"],
                "text": "opens with the organism",
            }
    return found


def overview_svg(schema: dict) -> str:
    """Sections down the left (those another section opens are indented under it), the sources they
    search on the right, one curve per section-source pair. Laid out here, not by a graph engine:
    a graph engine stacks 13 sections and 15 sources into an unreadable tangle."""
    row, node_h, left_w, indent = 58, 46, 300, 34
    source_x = left_w + 280
    opens = opened_by(schema)
    titles = {s["id"]: plain(s.get("title", s["id"])) for s in schema["sections"]}

    nodes, used_by_section, parent_of = [], {}, {}
    for i, section in enumerate(schema["sections"]):
        fields = list(walk_fields(section.get("fields")))
        tags = []
        for field in fields:
            for key in field_api_keys(field):
                api = schema["apis"].get(key)
                tag = api_tag(api) if api else ""
                if tag and tag not in tags:
                    tags.append(tag)
        used_by_section[section["id"]] = tags
        note = f"{len(fields)} field{'s' if len(fields) != 1 else ''}"
        if section["id"] in opens:
            parent_of[section["id"]] = opens[section["id"]]["parent"]
            note += f" · {opens[section['id']]['text']}"
        accent = (section.get("display_mapping") or {}).get("accent_color") or "#718096"
        nodes.append(
            {
                "id": section["id"],
                "y": i * row,
                "accent": accent,
                "label": f"{section.get('icon', '')} {titles[section['id']]}".strip(),
                "note": note,
            }
        )
    y_of = {n["id"]: n["y"] + node_h / 2 for n in nodes}

    # sources, ordered by where their sections are, so the curves cross as little as possible
    by_tag = {}
    for sid, tags in used_by_section.items():
        for tag in tags:
            by_tag.setdefault(tag, []).append(y_of[sid])
    order = sorted(by_tag, key=lambda t: (sum(by_tag[t]) / len(by_tag[t]), t))
    pitch = 34
    total_h = max(len(nodes) * row, len(order) * pitch)
    src_y = {
        t: (total_h - len(order) * pitch) / 2 + i * pitch + pitch / 2
        for i, t in enumerate(order)
    }

    width = source_x + 190
    pad = 20
    out = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" class="dgm-svg" '
            f'viewBox="0 0 {width + 2 * pad} {total_h + 2 * pad}" '
            f'width="{width + 2 * pad}" height="{total_h + 2 * pad}" '
            'font-family="Helvetica Neue, Helvetica, Arial, sans-serif">'
            f'<g transform="translate({pad} {pad})">'
        )
    ]
    out.append('<g class="dgm-edges">')
    for sid, tags in used_by_section.items():
        x1 = left_w
        for tag in tags:
            x2 = source_x
            y1, y2 = y_of[sid], src_y[tag]
            out.append(
                f'<path class="dgm-edge" data-ids="{esc(sid)} {esc(tag)}" fill="none" '
                f'd="M{x1} {y1} C{x1 + 110} {y1} {x2 - 110} {y2} {x2} {y2}"/>'
            )
    out.append("</g>")
    # "opens" connectors: a dashed rail under the parent, a tick to each section it opens
    out.append('<g class="dgm-rails">')
    for parent in dict.fromkeys(parent_of.values()):
        children = [n for n in nodes if parent_of.get(n["id"]) == parent]
        top = next(n for n in nodes if n["id"] == parent)["y"] + node_h
        out.append(f'<path d="M14 {top} V{y_of[children[-1]["id"]]}"/>')
        for child in children:
            out.append(f'<path d="M14 {y_of[child["id"]]} H{indent}"/>')
    out.append("</g>")
    for node in nodes:
        x = indent if node["id"] in parent_of else 0
        w = left_w - x
        out.append(
            f'<g class="dgm-node" data-id="{esc(node["id"])}"><rect x="{x}" y="{node["y"]}" width="{w}" '
            f'height="{node_h}" rx="8" fill="#fff" stroke="#d8dee4"/>'
            f'<rect x="{x}" y="{node["y"]}" width="6" height="{node_h}" rx="3" fill="{esc(node["accent"])}"/>'
            f'<text x="{x + 18}" y="{node["y"] + 20}" font-size="13" font-weight="700" fill="#1f2933">{esc(node["label"])}</text>'
            f'<text x="{x + 18}" y="{node["y"] + 36}" font-size="11" fill="#6b7785">{esc(node["note"])}</text></g>'
        )
    for tag in order:
        bg, fg = tag_color(tag, schema)
        w = 22 + 7.4 * len(tag)
        y = src_y[tag]
        out.append(
            f'<g class="dgm-node" data-id="{esc(tag)}"><rect x="{source_x}" y="{y - 12}" width="{w:.0f}" height="24" '
            f'rx="12" fill="{bg}" stroke="{fg}"/><text x="{source_x + w / 2:.0f}" y="{y + 4}" font-size="12" '
            f'font-weight="700" text-anchor="middle" fill="{fg}">{esc(tag)}</text></g>'
        )
    out.append("</g></svg>")
    return "".join(out)


def diagram_data(schema: dict) -> str:
    """The diagram as JSON (sections with their fields, sources with their URLs), for diagram.js."""
    opens = opened_by(schema)
    titles = {s["id"]: plain(s.get("title", s["id"])) for s in schema["sections"]}
    sources: dict[str, dict] = {}
    sections = []
    for section in schema["sections"]:
        fields = []
        labels = {
            f["id"]: plain(f.get("label") or f["id"])
            for f in walk_fields(section.get("fields"))
        }
        for field in walk_fields(section.get("fields")):
            tags = []
            for key in field_api_keys(field):
                api = schema["apis"].get(key)
                tag = api_tag(api) if api else ""
                if not tag:
                    continue
                if tag not in tags:
                    tags.append(tag)
                info = sources.setdefault(
                    tag, {"colors": list(tag_color(tag, schema)), "urls": []}
                )
                if api.get("url") and api["url"] not in info["urls"]:
                    info["urls"].append(api["url"])
            fields.append(
                {
                    "id": field["id"],
                    "label": labels[field["id"]],
                    "type": field["type"],
                    "required": bool(field.get("required")),
                    "sources": tags,
                    "needs": field.get("depends_on")
                    if field.get("depends_on") in labels
                    else None,
                }
            )
        accent = (section.get("display_mapping") or {}).get("accent_color") or "#718096"
        opened = opens.get(section["id"])
        sections.append(
            {
                "id": section["id"],
                "icon": section.get("icon", ""),
                "title": titles[section["id"]],
                "accent": accent,
                "parent": opened["parent"] if opened else None,
                "opens": opened["text"] if opened else "",
                "fields": fields,
            }
        )
    payload = json.dumps({"sections": sections, "sources": sources}, ensure_ascii=False)
    # "</" would end the script element
    return f'<script type="application/json" id="dgm-data">{payload.replace("</", "<\\/")}</script>'


def diagram_viewer(schema: dict, modal: bool = False) -> str:
    zoom = (
        '<button type="button" data-act="expand" title="Unfold every section to see its fields">Unfold</button>'
        '<button type="button" data-act="collapse" title="Fold every section">Fold</button>'
        '<button type="button" data-act="urls" aria-pressed="false" title="Show the URL of each source">URLs</button>'
        '<span class="dgm-sep"></span>'
        '<button type="button" data-act="out" title="Zoom out">−</button>'
        '<button type="button" data-act="in" title="Zoom in">+</button>'
        '<button type="button" data-act="fit">Fit</button>'
    )
    extra = (
        '<a class="dgm-link" href="diagram.html">Open the page ↗</a>'
        '<button type="button" data-close title="Close (Esc)">✕ Close</button>'
        if modal
        else '<button type="button" data-act="full" title="Full screen">⛶ Full screen</button>'
    )
    return (
        '<div class="dgm" data-diagram><div class="dgm-bar"><span class="dgm-title">Sections and sources</span>'
        f'<div class="dgm-tools">{zoom}{extra}</div></div>'
        '<div class="dgm-views"><div class="dgm-view" data-name="overview" data-fit="contain">'
        f'<div class="dgm-stage">{overview_svg(schema)}</div></div></div></div>'
    )


def diagram_page(schema: dict) -> Page:
    body = (
        "<p>How the form is put together: the sections of the form on the left (border in the "
        "section's own color; an indented section is opened by the one above it) and the data sources "
        "their fields search on the right, with the same badges as in the form. Hover a section or a "
        "source to follow its links, click a section to unfold its fields (an arrow on the left joins a "
        "field to the one it needs), click a source or use <em>URLs</em> to see where it is queried; "
        "drag to move, <kbd>Ctrl</kbd> + wheel or the buttons to zoom. "
        "Generated from <code>fdf_schema.json</code>.</p>"
        f"{diagram_viewer(schema)}{diagram_data(schema)}"
        '<p class="muted">Click a section to unfold its fields; click a source to show its URLs. '
        'Every field with its type and sources is on the <a href="fields.html">Fields</a> '
        "page; the same schema as a Mermaid chart (drawn by GitHub) is "
        f'<a href="{REPO_URL}/blob/main/docs/schema-diagram.md">docs/schema-diagram.md</a>.</p>'
    )
    return Page("diagram", "Diagram", "Reference", body, [], "fdf_schema.json")


# --- links, navigation, template -------------------------------------------------


def rewrite_links(body: str, page: Page, anchors: dict, source_dir: str) -> str:
    own = {i for _, i, _ in page.toc}

    def fix(match):
        href = match.group(1)
        if re.match(r"(https?:|mailto:)", href):
            return match.group(0)
        if href.startswith("#"):
            target = href[1:]
            if target in own or target not in anchors:
                return match.group(0)
            return f'href="{anchors[target]}#{target}"'
        path, _, fragment = href.partition("#")
        if path.endswith(".html"):  # already a page of this site
            return match.group(0)
        path = posixpath.normpath(posixpath.join(source_dir, path)) if path else ""
        known = {
            "README.md": "index.html",
            "docs/release-contract.md": "release-contract.html",
            "docs/schema-diagram.md": "diagram.html",
        }
        if path in known:
            return f'href="{known[path]}{"#" + fragment if fragment else ""}"'
        kind = "tree" if path.endswith("/") or "." not in Path(path).name else "blob"
        return (
            f'href="{REPO_URL}/{kind}/main/{path}{"#" + fragment if fragment else ""}"'
        )

    return re.sub(r'href="([^"]+)"', fix, body)


def text_of(body: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))).strip()


def build(root: Path, out: Path) -> None:
    schema = json.loads((root / "fdf_schema.json").read_text(encoding="utf-8"))
    intro, guide = guide_pages(root)
    pages = [*guide, *doc_pages(root)]
    pages += [
        sections_page(schema),
        fields_page(schema),
        sources_page(schema),
        organisms_page(schema),
    ]
    pages.append(diagram_page(schema))
    slugs = [p.slug for p in pages]
    assert len(slugs) == len(set(slugs)), f"duplicate page slugs: {slugs}"

    anchors = {}
    for page in pages:
        for _, anchor, _ in page.toc:
            anchors.setdefault(anchor, page.href)
        anchors.setdefault(page.slug, page.href)

    home_body, _ = render_markdown(re.sub(r"\A# .*\n", "", intro))
    home_body = rewrite_links(home_body, Page("index", "", "", ""), anchors, "")
    for page in pages:
        page.body = rewrite_links(
            page.body, page, anchors, "docs" if page.source.startswith("docs/") else ""
        )

    version = schema.get("version", "")
    fields = [f for s in schema["sections"] for f in walk_fields(s.get("fields"))]
    figures = [
        (version, "schema version", "changelog.html"),
        (len(schema["sections"]), "sections", "sections.html"),
        (len(fields), "fields", "fields.html"),
        (len(schema["apis"]), "data sources", "sources.html"),
    ]
    nav_order = [
        "Getting started",
        "Reference",
        "Writing the schema",
        "Operate and contribute",
        "More",
        "Project",
    ]
    by_group = {g: [p for p in pages if p.group == g] for g in nav_order}

    template = Template((THEME_DIR / "template.html").read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(THEME_DIR / "assets", out / "assets", dirs_exist_ok=True)

    def sidebar(current: str) -> str:
        parts = [
            f'<a class="nav-home{" active" if current == "index" else ""}" href="index.html">Overview</a>'
        ]
        for group in nav_order:
            if not by_group[group]:
                continue
            links = "".join(
                f'<li><a{" class=active" if p.slug == current else ""} href="{p.href}">{esc(p.title)}</a></li>'
                for p in by_group[group]
            )
            parts.append(f"<h4>{esc(group)}</h4><ul>{links}</ul>")
        return "".join(parts)

    def toc_html(page: Page) -> str:
        items = "".join(
            f'<li class="l{level}"><a href="#{esc(anchor)}">{esc(plain(name))}</a></li>'
            for level, anchor, name in page.toc
        )
        return f"<h4>On this page</h4><ul>{items}</ul>" if items else ""

    def write(name, **values):
        defaults = {"version": version, "repo": REPO_URL, "fair3r": FAIR3R_URL}
        (out / name).write_text(
            template.substitute({**defaults, **values}), encoding="utf-8"
        )

    index = []
    for page in pages:
        edit = f"{REPO_URL}/blob/main/{page.source}"
        content = (
            f'<p class="eyebrow">{esc(page.group)}</p><h1 id="{page.slug}">{esc(page.title)}</h1>{page.body}'
            f'<p class="edit"><a href="{edit}">Edit this page on GitHub</a></p>'
        )
        write(
            page.href,
            title=esc(page.title),
            sidebar=sidebar(page.slug),
            toc=toc_html(page),
            content=content,
            scripts="",
        )
        index.append(
            {
                "t": page.title,
                "g": page.group,
                "u": page.href,
                "x": text_of(page.body)[:6000],
            }
        )

    cards = [
        ("Quick start", "quick-start.html", "The shape of the file and a first field."),
        (
            "Field types",
            "field-types-reference.html",
            "Every field type, with its keys.",
        ),
        (
            "API configuration",
            "api-configuration.html",
            "Declare a search source and map its results.",
        ),
        ("Data sources", "sources.html", "The external services the form can search."),
        ("Fields", "fields.html", "Every field of the form, by section."),
        ("Changelog", "changelog.html", "What changed in each schema version."),
    ]
    tiles = "".join(
        f'<a class="card" href="{href}"><h3>{esc(title)}</h3><p>{esc(text)}</p></a>'
        for title, href, text in cards
        if any(p.href == href for p in pages)
    )
    figs = "".join(
        f'<a class="fig" href="{href}"><strong>{esc(v)}</strong><span>{esc(label)}</span></a>'
        for v, label, href in figures
    )
    home = (
        '<section class="hero">'
        '<button type="button" class="hero-map" data-open-diagram aria-haspopup="dialog" '
        'aria-label="Open the schema overview">'
        '<span class="hero-map-label">◫ Schema overview</span>'
        f'<span class="hero-map-thumb" aria-hidden="true">{overview_svg(schema)}</span></button>'
        '<p class="eyebrow">Phen-ICS · FAIR3R</p>'
        "<h1>FDF <span>schema</span> documentation</h1>"
        '<p class="lead">The declarative configuration behind the Fair3R Dataset Form: fields, '
        "search sources, visibility and output rules, validated against a contract.</p>"
        f'<div class="figures">{figs}</div></section><div class="cards">{tiles}</div>'
        f'<h2 id="about">About this repository</h2>{home_body}'
        f'<dialog id="dgm-modal" class="dgm-modal" aria-label="Schema overview">{diagram_viewer(schema, modal=True)}</dialog>'
        f"{diagram_data(schema)}"
    )
    write(
        "index.html",
        title="FDF schema documentation",
        sidebar=sidebar("index"),
        toc="",
        content=home,
        scripts="",
    )
    (out / "search-index.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8"
    )
    (out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"{len(pages) + 1} pages written to {out}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--out", type=Path, default=Path("_site"))
    args = parser.parse_args(argv)
    build(args.root.resolve(), args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

# SPDX-FileCopyrightText: 2026 CNRS
# SPDX-License-Identifier: CECILL-B
"""The documentation site builds, every internal link resolves, every API has its card."""

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.build_docs import build, gh_slug, walk_fields
from tools.validate_schema import ROOT, load_json


class BuildDocsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.site = Path(cls._tmp.name)
        build(ROOT, cls.site)
        cls.pages = {
            f.name: f.read_text(encoding="utf-8") for f in cls.site.glob("*.html")
        }

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_every_internal_link_and_anchor_resolves(self):
        ids = {
            name: set(re.findall(r'\sid="([^"]+)"', body))
            for name, body in self.pages.items()
        }
        broken = []
        for name, body in self.pages.items():
            for href in re.findall(r'href="([^"]+)"', body):
                if re.match(r"(https?:|mailto:)", href):
                    continue
                page, _, fragment = href.partition("#")
                page = page or name
                if page.startswith("assets/"):
                    if not (self.site / page).exists():
                        broken.append((name, href))
                elif page not in ids or (fragment and fragment not in ids[page]):
                    broken.append((name, href))
        self.assertEqual(broken, [])

    def test_every_api_has_a_card_and_every_field_a_row(self):
        schema = load_json(ROOT / "fdf_schema.json")
        for key in schema["apis"]:
            self.assertIn(f'id="{key}"', self.pages["sources.html"], key)
        for section in schema["sections"]:
            self.assertIn(
                f'id="{section["id"]}"', self.pages["fields.html"], section["id"]
            )

    def test_a_field_lists_each_source_once(self):
        row = re.search(
            r'<tr id="genes-allele_search">.*?</tr>',
            self.pages["fields.html"],
            re.DOTALL,
        ).group(0)
        tags = re.findall(r'class="chip"[^>]*>([^<]+)</a>', row)
        self.assertEqual(len(tags), len(set(tags)), tags)
        self.assertIn("organisms.html#routing-allele_search", row)

    def test_the_diagram_has_every_section_and_every_source_badge(self):
        schema = load_json(ROOT / "fdf_schema.json")
        page = self.pages["diagram.html"]
        for section in schema["sections"]:
            self.assertIn(f'data-id="{section["id"]}"', page, section["id"])
        for tag in ("ROR", "Alliance", "MouseMine", "MONDO"):
            self.assertIn(f'data-id="{tag}"', page, tag)
        self.assertNotIn("mermaid", page.lower().replace("a mermaid chart", ""))

    def test_the_home_page_opens_the_diagram_in_a_modal(self):
        home = self.pages["index.html"]
        self.assertIn("data-open-diagram", home)
        self.assertIn('id="dgm-modal"', home)
        self.assertIn('href="diagram.html"', home)

    def test_the_key_figures_lead_to_their_page(self):
        home = self.pages["index.html"]
        for href in ("changelog.html", "sections.html", "fields.html", "sources.html"):
            self.assertRegex(home, rf'<a class="fig" href="{href}"><strong>')
        schema = load_json(ROOT / "fdf_schema.json")
        for section in schema["sections"]:
            self.assertIn(
                f'id="{section["id"]}"', self.pages["sections.html"], section["id"]
            )

    def test_the_diagram_data_has_every_field_and_the_urls_of_the_sources(self):
        schema = load_json(ROOT / "fdf_schema.json")
        data = self.diagram_data()
        self.assertEqual(
            sum(len(s["fields"]) for s in data["sections"]),
            sum(len(list(walk_fields(s.get("fields")))) for s in schema["sections"]),
        )
        self.assertTrue(
            all(
                u.startswith("https://")
                for src in data["sources"].values()
                for u in src["urls"]
            )
        )
        self.assertIn(
            "https://www.mousemine.org/mousemine/service/search",
            data["sources"]["MouseMine"]["urls"],
        )
        allele = next(
            f
            for s in data["sections"]
            for f in s["fields"]
            if f["id"] == "allele_search"
        )
        self.assertEqual(allele["needs"], "gene_search")

    def diagram_data(self):
        found = re.search(
            r'<script type="application/json" id="dgm-data">(.*?)</script>',
            self.pages["diagram.html"],
            re.DOTALL,
        )
        return json.loads(found.group(1).replace("<\\/", "</"))

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_the_diagram_unfolds_a_section_and_shows_urls(self):
        script = (
            "const d=require('./docs-site/assets/diagram.js');"
            "const data=JSON.parse(require('fs').readFileSync(0,'utf8'));"
            'const rows=(s)=>(s.svg.match(/class="dgm-row"/g)||[]).length;'
            "const closed=d.render(data,{open:{},urls:false,pinned:{}});"
            "const genes=data.sections.find(s=>s.id==='genes');"
            "const open=d.render(data,{open:{genes:true},urls:false,pinned:{}});"
            "const urls=d.render(data,{open:{},urls:true,pinned:{}});"
            "console.log(JSON.stringify({closed:rows(closed),open:rows(open),want:genes.fields.length,"
            "urlsShown:urls.svg.includes('https://api.ror.org'),urlsHidden:closed.svg.includes('https://api.ror.org'),"
            "taller:open.height>closed.height}));"
        )
        result = subprocess.run(
            ["node", "-e", script],
            input=json.dumps(self.diagram_data()),
            capture_output=True,
            text=True,
            cwd=ROOT,
            check=True,
        )
        got = json.loads(result.stdout)
        self.assertEqual((got["closed"], got["open"]), (0, got["want"]))
        self.assertTrue(got["urlsShown"] and not got["urlsHidden"] and got["taller"])

    def test_the_readme_sections_become_pages(self):
        for title in ("Quick start", "Field types reference", "API configuration"):
            self.assertIn(
                f"{gh_slug(title)}.html",
                self.pages["index.html"] + self.pages["quick-start.html"],
            )
            self.assertTrue((self.site / f"{gh_slug(title)}.html").exists(), title)

    def test_the_search_index_covers_the_pages(self):
        self.assertTrue((self.site / "search-index.json").stat().st_size > 1000)


if __name__ == "__main__":
    unittest.main()

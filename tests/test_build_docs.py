# SPDX-FileCopyrightText: 2026 CNRS
# SPDX-License-Identifier: CECILL-B
"""The documentation site builds, every internal link resolves, every API has its card."""

import re
import tempfile
import unittest
from pathlib import Path

from tools.build_docs import build, gh_slug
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

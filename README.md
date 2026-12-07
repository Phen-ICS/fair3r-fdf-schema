# FAIR3R FDF Schema

**Declarative form configuration** that drives the Fair3R Dataset Form (FDF) — a guided wizard for creating and editing FAIR datasets in CKAN.

The configuration declares fields, API mappings, visibility and output rules. The CKAN runtime implements their behavior, validates submitted answers, resolves identifiers and converts metadata for publication. Configuration validation does not prove scientific correctness or export fidelity.

Validate changes locally:

```sh
python -m pip install -r requirements-dev.txt
python tools/validate_schema.py
python -m unittest discover -s tests -v
python tools/i18n.py check --locale fr
```

The [FDF contract](schema/fdf-contract.schema.json) describes the configuration language; `fdf_schema.json` is an instance of that contract. See the [release and consumer requirements](docs/release-contract.md) for immutable bundles, dataset provenance and the remaining CKAN work.

---

## Quick start

```jsonc
{
  "$schema": "./schema/fdf-contract.schema.json",
  "version": "3.1.0",
  "meta": { ... },
  "apis": { ... },
  "vocabularies": { ... },
  "sections": [ ... ]
}
```

The file has three top-level blocks:

| Block | Purpose |
|---|---|
| **`apis`** | External data sources consumed by `api_search` fields |
| **`vocabularies`** | Reusable controlled lists (`select`, `multi_select`, presets) |
| **`sections`** | What the user sees — order, fields, conditions, output mapping |

---

## How it works

```
You edit fdf_schema.json
        │
        ▼
Frontend reads schema → builds form dynamically
        │
        ▼
User fills form → JSON output stored in fdf_output_json
        │
        ▼
Backend reads same schema → validates → maps to DataCite → publishes to CKAN
```

Deploy a validated, versioned configuration together with a compatible CKAN runtime. Existing datasets retain the interpretation of the configuration used to collect them.

---

## Reading the schema

### Minimal structure

```json
{
  "apis": {},
  "vocabularies": {},
  "sections": []
}
```

### Minimal working example

```json
{
  "vocabularies": {
    "yes_no": [
      { "value": "yes", "label": "Yes" },
      { "value": "no", "label": "No" }
    ]
  },
  "sections": [
    {
      "id": "general",
      "title": "General Information",
      "fields": [
        {
          "id": "title",
          "label": "Title",
          "type": "text",
          "required": true,
          "output": { "path": "titles", "mode": "append", "tpl": { "title": "$value" } }
        },
        {
          "id": "validated",
          "label": "Data validated",
          "type": "select",
          "vocabulary": "yes_no",
          "output": { "path": "notes", "mode": "set" }
        }
      ]
    }
  ]
}
```

---

## Field types reference

### `text` — short free-text field

```json
{
  "id": "my_text",
  "label": "Title",
  "type": "text",
  "required": true,
  "output": { "path": "title", "mode": "set" }
}
```

### `textarea` — long structured text

```json
{
  "id": "abstract",
  "label": "Abstract",
  "type": "textarea",
  "rows": 6,
  "output": {
    "path": "descriptions",
    "mode": "append",
    "tpl": { "description": "$value", "descriptionType": "Abstract" }
  }
}
```

### `number` — numeric with bounds

```json
{
  "id": "publication_year",
  "label": "Publication Year",
  "type": "number",
  "min": 2000,
  "max": 2030,
  "output": { "path": "publicationYear", "mode": "set_int" }
}
```

### `select` — single choice from fixed options

```json
{
  "id": "resource_type",
  "label": "Resource Type",
  "type": "select",
  "options": [
    { "value": "Dataset", "label": "Dataset" },
    { "value": "Image", "label": "Image" }
  ],
  "output": {
    "path": "types",
    "mode": "append",
    "tpl": { "resourceType": "$value" }
  }
}
```

Without a `default`, the browser still shows the first `<option>` as selected — the field only has no *real* value once the user explicitly picks a different one or an empty option. For an optional field (`required: false`, no `default`) where that would be misleading, add `{ "value": "", "label": "— Not specified —" }` as the first option: `mode: "append_if"` already skips the empty string, so nothing gets submitted until the user actually chooses. See `sections.disease.disease_source`.

### `checkbox_group` — boolean toggles that open sections

```json
{
  "id": "intervention_types",
  "label": "Select interventions",
  "type": "checkbox_group",
  "options": [
    {
      "value": "GENE",
      "label": "Genetic Modification",
      "opens_section": "genes"
    }
  ]
}
```

### `multi_select` — multiple selection from a vocabulary

```json
{
  "id": "contributor_roles",
  "label": "CRediT Roles",
  "type": "multi_select",
  "vocabulary": "credit_roles",
  "output": {
    "path": "contributors",
    "mode": "append_from_array"
  }
}
```

### `api_search` — remote search with manual fallback

```json
{
  "id": "gene_search",
  "label": "Gene Symbol",
  "type": "api_search",
  "api": "mygene",
  "allow_manual": true,
  "show_xrefs": true,
  "xref_concept": "Gene",
  "placeholder": "E.g. Apoe...",
  "output": {
    "path": "subjects",
    "mode": "append",
    "tpl": {
      "subject": "$label",
      "subjectScheme": "$scheme",
      "valueURI": "$id"
    }
  }
}
```

- **`show_xrefs`** — displays the selected result's cross-reference links (its mapper's `xrefs` / `xref_from_extra`, see [Mapper extras & cross-references](#mapper-extras--cross-references)) under the field
- **`xref_concept`** — labels which concept those cross-references belong to (e.g. `"Gene"`, `"Allele"`), so the app can group/tell apart the xrefs of two different `api_search` fields shown in the same repeatable row (e.g. `gene_search`'s MGI/RGD/ZFIN links vs. `allele_search`'s own MGI allele / Alliance links)
- Don't hardcode a label prefix into `subject` (e.g. `"Gene: $label"`) — write the raw value and let `display_mapping.labels[subjectScheme]` supply the prefix shown on the dataset page, see [Display mapping](#display-mapping)

### `preset_or_search` — quick presets + API fallback

```json
{
  "id": "organism_choice",
  "label": "Model Organism",
  "type": "preset_or_search",
  "vocabulary": "organism_presets",
  "search_api": "ols_ncbitaxon",
  "output": {
    "path": "subjects",
    "mode": "append",
    "tpl": {
      "subject": "$label",
      "subjectScheme": "NCBITaxon",
      "valueURI": "$id"
    }
  }
}
```

### Auto-filled but editable field (`bind_to`)

A plain field can be wired to copy a value out of a related `api_search` field's selected result, while staying editable — use this when auto-fill from the API isn't always reliable. `sections.genes.mutationType_display` is a real example: it's filled from whichever allele the user picked, but the user can type over it when the API had nothing useful:

```json
{
  "id": "allele_search",
  "type": "api_search",
  "api": "ensembl_allele",
  "update_display_field": "mutationType_display"
},
{
  "id": "mutationType_display",
  "label": "Mutation Type",
  "type": "text",
  "allow_manual": true,
  "dependent_on_field": "allele_search",
  "bind_to": "consequenceType || geneMutationType",
  "help": "Auto-filled from the allele search when the API provides it. If it stays empty or looks wrong, enter it manually."
}
```

- **`update_display_field`** (on the `api_search` field) — names the field that should receive data from the selected result
- **`bind_to`** (on the display field) — the key read from the selected result's `mapper.extra` (see [Mapper extras & cross-references](#mapper-extras--cross-references)); accepts a `"a || b"` fallback chain, tried in order, same as an output `tpl`
- **`dependent_on_field`** — the field that triggers the auto-fill, and whose changes should reset this one
- Leave off `readonly` (or set it `false`) so the field stays editable, and write a `help` text that tells the user when to fill it in themselves

---

## Output mapping

Every field that should persist data needs an `output` block:

| Key | Description |
|---|---|
| `path` | Destination key in the FDF JSON |
| `mode` | How to write: `set`, `append`, `set_int`, `collect_object`, `append_if`, etc. |
| `tpl` | Template for the output object (`$value`, `$label`, `$id`, `$scheme` placeholders) |
| `obj_key` | Key inside a repeated object (for repeatable sections) |

Common modes:

- **`set`** — overwrite the path
- **`append`** — push to an array
- **`set_int`** — set as integer
- **`collect_object`** — gather all `obj_key` values into an array of objects
- **`append_if`** — append only if value is non-empty

`subjectScheme` is usually a literal string (`"UBERON"`, `"MONDO"`...). Use `"$scheme"` instead when the field's `api` can match more than one ontology at once (`extra_params.ontology: "so,ncit"`, see [Mapper strategies](#mapper-strategies)): it resolves per selected result, from OLS4's own `ontology_prefix` for that result, instead of a single scheme fixed for the whole field. A field with a single-ontology `api` doesn't need this — keep the literal string.

---

## Display mapping

Control how data renders on the dataset page:

```json
"display_mapping": {
  "source": "subjects",
  "filter": { "subjectScheme": "GeneID" },
  "display_type": "list_links"
}
```

| Key | Description |
|---|---|
| `source` | Which output path(s) to read (`"subjects"`, `["subjects"]`, `"fundingReferences"`…) |
| `filter` | Restricts to matching entries, e.g. `{ "subjectScheme": "GeneID" }` or `{ "subjectScheme": [...] }` for several schemes at once (used by `composite` to pull multiple fields into one block) |
| `labels` | Maps each `subjectScheme` in `filter` to the label shown before its value on the dataset page (mainly for `composite`), e.g. `{ "geneAccessionId": "Gene" }` — this is why field `output.tpl.subject` should hold the raw value, not a hardcoded `"Gene: $label"` prefix |
| `display_type` | How the entries are rendered, see table below |

Available display types:

| Type | Use case |
|---|---|
| `composite` | Assembles multiple fields into one block |
| `authors_merged` | Merges creators and contributors |
| `descriptions` | Renders DataCite descriptions (Abstract, Methods…) |
| `list_links` | List with clickable URLs |
| `list_links_with_scheme` | Links with scheme labels (EFO, UBERON…) |
| `badges` | Short lists as visual tags |
| `text` | Raw text output |
| `related_identifiers` | Related resources table |

---

## Conditional visibility

### Section-level condition

```json
{
  "id": "genes",
  "condition": {
    "type": "checkbox_includes",
    "field_id": "intervention_types",
    "value": "GENE"
  }
}
```

### Field-level visibility

```json
{
  "id": "allele_search",
  "visible_if": {
    "field": "gene_search",
    "not_empty": true,
    "taxon_not_in": ["8364", "9544"]
  }
}
```

### Organism-trigger condition

```json
{
  "id": "strain",
  "condition": {
    "type": "organism_trigger",
    "trigger": "strain_search"
  }
}
```

---

## Repeatable sections

```json
{
  "id": "contributors",
  "title": "Contributors",
  "repeatable": true,
  "initial_instances": 0,
  "repeat_label": "Contributor",
  "add_label": "+ Add Contributor",
  "prefill_from_user": {
    "fields": {
      "nameType": { "value": "Personal" },
      "given_name": { "profile": "given_name" },
      "family_name": { "profile": "family_name" },
      "orcid": { "profile": "orcid_url", "label_profile": "name" },
      "affiliation": { "profile": "affiliation_ror", "label_profile": "affiliation_name", "search_profile": "affiliation_name" }
    }
  },
  "output": {
    "path": "contributors",
    "mode": "collect_object"
  },
  "fields": [ ... ]
}
```

`prefill_from_user` (optional, repeatable sections only) lets the consumer offer to fill an **empty** instance from the profile of the signed-in user, and stop offering it once the person is in the section. Each key of `fields` is a field id of the section. `value` is a fixed value (an option, for a `select`); `profile` names a key of the profile the consumer holds; `label_profile` names the key of its label (for an `api_search` field, whose value is an id and a label). Give either `value`, or `profile` and/or `search_profile`: `search_profile` names a key whose text is typed in the search of a search field (so the person picks the result) when `profile` has no value to select one, for example an employer known by name only. The keys of the profile belong to the consumer: ckanext-fair3r offers `given_name`, `family_name`, `name` and `orcid_url` (the iD of the user's linked ORCID account, with the name of its public record), and `affiliation_name` and `affiliation_ror` (the current public employment of that record, with its ROR when ORCID gives one). Without a profile, nothing is offered.

- **`initial_instances`**: `0` = no pre-filled rows; `1` = one row shown by default
- Only works when `repeatable: true`

---

## Dynamic actions (`on_change`)

Trigger actions when a field value changes:

```json
{
  "id": "organism_choice",
  "on_change": [
    {
      "action": "reset_fields",
      "fields": ["gene_search", "allele_search", "strain_search"]
    }
  ]
}
```

Currently supported action: **`reset_fields`** — clears target fields and their API selections. Use when changing the organism to prevent stale gene/allele data.

---

## API configuration

Define external sources in the `apis` block:

```json
{
  "my_api": {
    "label": "MyGene.info",
    "url": "https://mygene.info/v3/query",
    "query_param": "q",
    "extra_params": {
      "fields": "symbol,name,taxid"
    },
    "extra_params_from_context": {
      "species": "organism_taxon_id"
    },
    "result_path": "hits",
    "result_limit": 8,
    "mapper": {
      "strategy": "flat_object",
      "label": "{{symbol}}",
      "sublabel": "{{name}}",
      "id": "https://identifiers.org/ncbigene:{{_id}}",
      "scheme": "geneAccessionId"
    }
  }
}
```

Key fields:

| Field | Description |
|---|---|
| `url` | API endpoint |
| `query_param` | Search parameter name |
| `extra_params` | Fixed query parameters |
| `extra_params_from_context` | Dynamic params from form fields |
| `path_params_from_context` | URL path variables from form fields |
| `result_path` | JSON path to results array |
| `result_limit` | Max results shown |
| `depends_on` | Parent field that must be filled first |
| `api_by_taxon` | Switch API based on selected organism |
| `mapper` | Transform API response → FDF item |

### Mapper strategies

- **`flat_object`** — flat result items
- **`nested_object`** — nested structure
- **`array`** — direct array mapping
- **`array_find`** — find-by-key strategy
- **`obo_ontology`** — OLS4's `/api/select` response shape. Without an explicit `label`/`id`/`sublabel` template, falls back to `item.label`, `item.iri`, `item.description || item.obo_id`. Every OLS4 ontology API in this schema (`ols_mondo`, `ols_uberon`, `ols_pato`...) uses this strategy with just `"scheme": "<ONTOLOGY>"` and no other config needed.

  `extra_params.ontology` can list more than one OLS4 ontology at once (`"ontology": "so,ncit"`): OLS4 returns results from either, ranked together by relevance. Each result's real ontology (`item.ontology_prefix`, e.g. `"SO"` or `"NCIT"`) is what the per-result source badge and `output.tpl.subjectScheme: "$scheme"` resolve to — not the field's single static `mapper.scheme`, which only matters as a fallback (e.g. for a manually typed value with no selected result). See `sections.genes.mutationType_so` for a worked example.

### Mapper extras & cross-references

Beyond `label` / `sublabel` / `id` / `scheme`, a mapper can attach extra per-item data and describe how to link out to related records:

```json
"mapper": {
  "strategy": "array",
  "label": "{{symbolText || symbol || id}}",
  "id": "{{id}}",
  "scheme": "alleleAccessionId",
  "source_tag": "Alliance",
  "uri": "https://www.alliancegenome.org/allele/{{id}}",
  "id_candidates": [
    { "tpl": "https://identifiers.org/ncbigene:{{entrezgene}}" },
    { "tpl": "https://www.ensembl.org/id/{{ensembl.gene}}" }
  ],
  "xrefs": {
    "mgi": { "condition": "{{id}}", "id": "{{id}}", "label": "MGI", "uri": "https://www.informatics.jax.org/allele/{{id}}" }
  },
  "extra": {
    "alleleSymbol": "{{symbolText}}",
    "geneMutationType": "{{molecularConsequence[0] || variantType[0]}}"
  }
}
```

| Key | Description |
|---|---|
| `extra` | Per-item key/value data carried on the selected result; read later via `bind_to` on another field, or `$key` in this field's own `output.obj` |
| `uri` | Direct link template to the source database's own page for the selected item |
| `xrefs` | Named cross-reference links (`id`/`label`/`uri`, gated by `condition`) shown alongside the result, keyed by source (e.g. `mgi`, `alliance`) |
| `xref_from_extra` | Builds one cross-reference from a single `"PREFIX:ID"` string in `extra`, looked up in `xref_catalog` — instead of a static `xrefs` block |
| `xref_from_extra_array` | Same lookup, but for an `extra` key holding several `"PREFIX:ID"` accessions at once (comma-separated), e.g. an ontology term's `database_cross_reference` list — builds one cross-reference per accession. See `ols_mondo` |
| `id_candidates` | Ordered fallback list of id templates, tried when the primary `id` template resolves empty (e.g. a gene missing `entrezgene`) |
| `array_dedupe_by_taxid` | For a result field that can hold several entries across species (e.g. `mygene`'s `ensembl.gene`), keeps only the one matching the result's own taxon: reads `path`/`field` to locate the array, `taxid_field` to match entries by taxon id, and falls back to `prefix_by_taxid` (an expected id-prefix per taxid, e.g. `ENSMUSG` for mouse) when the entry itself carries no usable taxid |
| `detail_fetch` | After a result is selected, fetches a per-item detail endpoint and merges its data into `extra` (see below) |

### Detail fetch (secondary lookup after selection)

Sometimes the search endpoint itself can't carry the data you need — Alliance Genome's allele search tags every single allele with the same generic `alterationType` (`"allele"`), not its actual mutation description. `detail_fetch` lets a mapper fire a second request, scoped to the one result the user picked, and pull richer data from there:

```json
"mapper": {
  "strategy": "array",
  "extra": {
    "geneMutationType": "{{molecularConsequence[0] || variantType[0]}}"
  },
  "detail_fetch": {
    "url": "https://www.alliancegenome.org/api/allele/{{id}}",
    "extra": {
      "geneMutationType": "{{allele.relatedNotes.[?noteType.name=mutation_description].freeText}}"
    }
  }
}
```

- `url` — detail endpoint template, interpolated from the selected result's own fields (here `{{id}}`)
- `extra` — additional/override key-value pairs read from the detail response, using the same `{{...}}` templating (JMESPath-style filters included, e.g. `[?noteType.name=mutation_description]`) as the main mapper
- Keep a value in the main `mapper.extra` too when you can (as above) — it's what shows immediately, while `detail_fetch` fills in or overrides it once the second request resolves

Used by `alliance_allele_search_mouse` / `alliance_allele_search_rat` to pull the free-text `mutation_description` note from Alliance Genome's per-allele API, since the search endpoint alone can't tell a knockout from a point mutation.

`detail_fetch.extra` can also feed `xref_from_extra_array` (above) instead of a plain field — OLS4's lightweight `/api/select` never includes a term's cross-references, only its per-term detail endpoint does. `ols_mondo` uses this to show/store DOID, OMIM, Orphanet, MeSH, NCIT, UMLS and SNOMED CT cross-references once a disease is selected:

```json
"mapper": {
  "strategy": "obo_ontology",
  "scheme": "MONDO",
  "xref_from_extra_array": "disease_xrefs_raw",
  "extra": {
    "disease_xrefs_raw": "{{annotation.database_cross_reference}}"
  },
  "detail_fetch": {
    "url": "https://www.ebi.ac.uk/ols4/api/ontologies/mondo/terms?short_form={{short_form}}",
    "extra": {
      "disease_xrefs_raw": "{{_embedded.terms[0].annotation.database_cross_reference}}"
    }
  }
}
```

Note the `url` queries `short_form` as a plain parameter (`MONDO_0007739`, straight from the search result) rather than OLS4's "canonical" term-detail path, which takes the term's full IRI *double* URL-encoded — `detail_fetch.url` only does plain `{{...}}` substitution, no encoding, so a path segment like that would come out malformed. Querying by `short_form`/`obo_id` sidesteps the problem entirely and works on any OLS4 ontology, not just MONDO.

Key fields at the API level (sibling of `mapper`, not inside it):

| Key | Description |
|---|---|
| `source_tag` / `dynamic_source_tag` | Labels which data source produced a result, shown as a badge; `dynamic_source_tag: true` lets the badge vary per result instead of being fixed to the API's own name |
| *(none — automatic)* | An `obo_ontology` mapper's badge needs no `source_tag` at all: it's always the result's own `ontology_prefix`. Every badge (set this way or via `source_tag`/`dynamic_source_tag`) also gets a color automatically — a fixed blue for names already in `xref_catalog`/`source_tag`/`allele_source_label`, a stable hash-picked color from a small palette for anything else, so a new ontology or source never needs its own color configured |
| `exclude_categories` | Drops result categories the API returns but this field shouldn't show (e.g. `variant` on an allele search) |
| `query_prefix_with_gene` | Prefixes the search query with the selected gene symbol before calling the API |
| `provides_chromosome_location` | Marks an API (e.g. `mygene`) as a source for auto-filling `gene_chromosome_location` |
| `api_fallback` | Per-taxon list of backup APIs to try if the `api_by_taxon` API for that taxon fails or returns nothing |

### Taxon-based API routing

```json
{
  "api": "ensembl_allele",
  "api_by_taxon": {
    "10090": "alliance_allele_search_mouse",
    "10116": "alliance_allele_search_rat",
    "8364": "alliance_variant_search"
  }
}
```

The API automatically switches based on the selected organism's taxon ID.

### Deprecating an API

When a service or a source is replaced (for example the Disease Ontology by MONDO), keep the old entry in `apis` and declare the replacement on it:

```json
"ols_doid": {
  "label": "Disease Ontology (OLS4)",
  "url": "https://www.ebi.ac.uk/ols4/api/select",
  "mapper": { "strategy": "obo_ontology", "scheme": "DOID" },
  "deprecated": {
    "since": "2026-11-10",
    "replaced_by": "ols_mondo",
    "reason": "Diseases come from MONDO only."
  }
}
```

- `since` (date, `YYYY-MM-DD`) and `replaced_by` (an existing API) are required, `reason` is free text.
- Point every field that used the old API (`api`, `search_api`, `api_by_taxon`, `api_fallback`) at the replacement: the validator rejects a field that still names a deprecated API.
- The replacement must be a live API (no chains of deprecations).
- **Same terms behind a new endpoint** (same `mapper.scheme`, for example OLS3 to OLS4): stored answers stay valid, only the URL changes.
- **A source replaced by another** (different `mapper.scheme`): answers already stored in datasets (`subjectScheme` / `valueURI`) are re-resolved in the replacement by a consumer-side migration. The old `mapper.scheme` must be fixed (not `"$scheme"`) and must not be used by a live API, otherwise stored terms could not be told apart; the validator checks both.
- `tools/check_apis.py` still probes a deprecated API but a failure there does not fail the daily check.

---

## Vocabularies

Reusable controlled lists referenced by `select`, `multi_select`, and `preset_or_search`:

```json
{
  "vocabularies": {
    "credit_roles": {
      "label": "CRediT roles",
      "items": [
        { "id": "...", "label": "Conceptualization" },
        { "id": "...", "label": "Data Curation" }
      ]
    }
  }
}
```

The `organism_presets` vocabulary includes 15+ model organisms with emoji icons, taxon IDs, and Ensembl species mappings.

---

## Cross-reference catalog (`xref_catalog`)

A top-level dictionary that standardizes how an identifier (gene, allele, disease...) resolves to a source database and a clickable URI, independent of which field, API, or concept produced the id. Keyed by the identifier's own prefix (`"DOID"`, `"OMIM"`, `"MGI"`...), uppercased:

```json
"xref_catalog": {
  "MGI": {
    "db": "mgi",
    "label": "MGI",
    "uri": "https://www.informatics.jax.org/allele/MGI:{{id_suffix}}",
    "provider_aliases": ["MOUSE"]
  },
  "DOID": {
    "db": "doid",
    "label": "Disease Ontology",
    "uri": "https://identifiers.org/{{id}}"
  }
}
```

| Key | Description |
|---|---|
| `db` | Internal source key |
| `label` | Display label for the badge/link |
| `uri` | Link template. `{{id_suffix}}` is the identifier with its prefix stripped (e.g. `MGI:` → the rest); `{{id}}` is the full accession as-is (e.g. `DOID:12858`) — use whichever the target site's URL actually needs (most identifiers.org-backed entries just need `{{id}}`; a site with its own URL scheme, like OMIM's `omim.org/entry/{{id_suffix}}`, needs the bare suffix) |
| `provider_aliases` | Alternate provider names, as returned by some APIs, that should resolve to this same entry |

Looked up by `mapper.xref_from_extra` / `mapper.xref_from_extra_array` (see [Mapper extras & cross-references](#mapper-extras--cross-references)) from any `"PREFIX:ID"`-shaped accession, whatever field or concept it came from — a disease's `DOID:12858` and a gene's `MGI:12345` both resolve through this same catalog. A prefix with no entry here is simply skipped (no cross-reference shown), so adding a new one is always safe — and the reverse also holds: to stop a prefix from showing up as a cross-reference badge, remove its entry here rather than touching the field or API that produces the raw accession list. `sections.disease.disease_search` (MONDO) deliberately keeps only `DOID`, `OMIM`, `ORPHANET` and `MESH` this way, even though Mondo's own `database_cross_reference` list also includes `NCIT`, `UMLS` and `SCTID` — the consortium decided a handful of well-known disease databases is enough for resilience, and showing every cross-reference Mondo happens to carry would crowd the form. The list is alphabetical by prefix, not ranked by importance (checked live: Huntington disease's own list runs `DOID, GARD, ICD10CM, ICD10WHO, ICD9, MEDGEN, MESH, MedDRA, NANDO, NCIT, OMIM, Orphanet, SCTID, UMLS, icd11.foundation`), so truncating to the first few raw entries instead of naming the databases would often drop `OMIM`/`Orphanet` and keep whatever sorts earlier alphabetically — naming the databases in `xref_catalog` is what makes the limit deterministic.

Organism presets point into the catalog via `allele_source_label` (e.g. `"allele_source_label": "MGI"` on the mouse preset), so the UI knows which cross-reference database to prioritize for a given species.

---

## Practical changes

### Change a label or placeholder

Edit the field directly:

```json
{
  "id": "gene_search",
  "label": "Gene (symbol, name or ID)",
  "placeholder": "E.g. Apoe, MGI:88057"
}
```

### Add a new section

Add an object to the `sections` array:

```json
{
  "id": "funding",
  "title": "Funding Information",
  "icon": "$",
  "open_default": false,
  "fields": [
    {
      "id": "funder_name",
      "label": "Funder Name",
      "type": "text",
      "output": {
        "path": "fundingReferences",
        "mode": "append",
        "tpl": { "funderName": "$value" }
      }
    }
  ],
  "display_mapping": {
    "source": "fundingReferences",
    "display_type": "list"
  }
}
```

### Add a linked DOI field

```json
{
  "id": "linked_doi",
  "label": "Linked DOI",
  "type": "text",
  "placeholder": "10.1234/example.doi",
  "output": {
    "path": "relatedIdentifiers",
    "mode": "append",
    "tpl": {
      "relatedIdentifier": "$value",
      "relatedIdentifierType": "DOI",
      "relationType": "IsSupplementTo"
    }
  }
}
```

### Make a section conditional

```json
{
  "id": "sequencing",
  "condition": {
    "type": "checkbox_includes",
    "field_id": "intervention_types",
    "value": "SEQ"
  }
}
```

### Change the API per taxon

```json
{
  "id": "allele_search",
  "type": "api_search",
  "api": "ensembl_allele",
  "api_by_taxon": {
    "10090": "alliance_allele_search_mouse",
    "10116": "alliance_allele_search_rat"
  }
}
```

### Add an auto-filled but editable field

Pair an `api_search` field with a `text` field the user can still type into when the API doesn't have the data — see [Auto-filled but editable field](#auto-filled-but-editable-field-bind_to) for the full explanation:

```json
{
  "id": "allele_search",
  "type": "api_search",
  "api": "my_allele_api",
  "update_display_field": "mutation_type"
},
{
  "id": "mutation_type",
  "label": "Mutation Type",
  "type": "text",
  "allow_manual": true,
  "dependent_on_field": "allele_search",
  "bind_to": "geneMutationType",
  "help": "Auto-filled when the API provides it; enter manually otherwise."
}
```

Make sure the API's `mapper.extra` actually sets the key referenced by `bind_to` (here `geneMutationType`) — otherwise the field will just stay empty and rely entirely on manual entry.

---

## Glossary of JSON keys

| Key | Meaning |
|---|---|
| `condition` | Visibility condition for a section |
| `visible_if` | Visibility condition for a field |
| `repeatable` | Section can be repeated |
| `initial_instances` | Pre-filled rows for repeatable sections |
| `prefill_from_user` | On a repeatable section: which of its fields the consumer may fill in an empty instance from the signed-in user's profile (`fields.<id>.value` fixed, or `.profile` / `.label_profile` / `.search_profile` keys of the profile), see "Repeatable sections" |
| `depends_on` | Parent field required before API query |
| `deprecated` | On an API: `since`, `replaced_by` (and `reason`) of a retired API, see "Deprecating an API" |
| `api` | Default API for `api_search` fields |
| `api_by_taxon` | Dynamic API selection by organism |
| `on_change` | Actions triggered on field change |
| `bind_to` | Reads a key (or `"a || b"` fallback chain) from a related result's `mapper.extra` into this field's value, editable unless `readonly` |
| `update_display_field` | On an `api_search` field: which field to push the selected result's `extra` data into |
| `dependent_on_field` | The field whose selection/change drives this field's auto-fill or reset |
| `show_xrefs` | On an `api_search` field: display the selected result's cross-reference links under the field |
| `xref_concept` | On an `api_search` field: labels which concept (`"Gene"`, `"Allele"`…) its cross-references belong to, so several such fields in the same row don't get their xrefs mixed up |
| `mapper.extra` | Per-item key/value data carried on an API result, read via `bind_to` or `$key` in `output.obj` |
| `mapper.xrefs` / `xref_from_extra` / `xref_from_extra_array` | Cross-reference links shown for a result: static, derived from a single `"PREFIX:ID"` in `extra`, or from several at once (comma-separated) |
| `output.tpl.subjectScheme: "$scheme"` | Resolves per selected result from an `obo_ontology` result's own `ontology_prefix`, instead of the field's single static `mapper.scheme` — for a field whose `api` searches more than one OLS4 ontology at once |
| `mapper.id_candidates` | Fallback `id` templates tried in order when the primary one resolves empty |
| `mapper.detail_fetch` | Secondary API call, scoped to the selected result, to enrich `extra` with data the search endpoint didn't provide |
| `source_tag` / `dynamic_source_tag` | Badge naming the data source of a result; dynamic variant varies per result |
| `exclude_categories` | Result categories to drop from an API response |
| `query_prefix_with_gene` | Prefixes the search query with the selected gene symbol |
| `provides_chromosome_location` | Flags an API as a source for gene chromosome location auto-fill |
| `api_fallback` | Per-taxon backup APIs tried if the routed `api_by_taxon` API fails |
| `xref_catalog` | Top-level dictionary standardizing id → source database → URI resolution |
| `output.path` | Destination in FDF JSON |
| `output.mode` | Write mode (`set`, `append`, `collect_object`…) |
| `output.tpl` | Value mapping template |
| `output.obj` | Auxiliary fields for enrichment |
| `display_mapping` | Dataset page rendering rules |
| `display_mapping.labels` | Maps a `subjectScheme` to the label shown before its value on the dataset page — keep the prefix here, not baked into `output.tpl.subject` |

---

## Debugging checklist

### API field returns nothing

1. Verify organism is selected
2. Check `depends_on` (parent field filled?)
3. Check `api_by_taxon` (taxon mapped?)
4. Check `result_path` and `mapper` in the API definition
5. Ensure `allow_manual: true` for fallback

### Value visible in form but missing in output

1. Check `output.path`
2. Check `output.mode`
3. Verify template placeholders (`$value`, `$label`, `$id`)
4. Check `append_if` — may skip empty values

### Cross-references not showing for a result

1. Does the search endpoint's own response actually carry them? OLS4's lightweight `/api/select` usually doesn't (check a raw response) — if so, this needs `mapper.detail_fetch` (see [Detail fetch](#detail-fetch-secondary-lookup-after-selection)), not `mapper.xrefs`/`xref_from_extra*` alone
2. Check the accession's prefix has a matching entry in `xref_catalog` (uppercased) — an unmapped prefix is silently skipped, not an error
3. For `xref_from_extra_array`: check the named `extra` key actually resolves to a comma-separated list, not an empty string (test the `detail_fetch.url` by hand first)

### Value in JSON but not shown on dataset page

1. Check `display_mapping.source`
2. Check `display_mapping.display_type`
3. Check `filter` — may be too restrictive

### DataCite mapping missing

1. Check the field's `output` mapping
2. Check normalization in `lib/fdf/datacite_converter.py`
3. Verify expected type (array / object / string)

---

## Best practices

- **Unique IDs** — avoid collisions between fields
- **Always define `output`** — without it, values are visual only, not persisted
- **Add `display_mapping`** — data exists but won't show without it
- **`allow_manual: true`** on critical `api_search` fields — keeps form usable when APIs are down
- **`depends_on` / `dependent_on_field`** — prevents invalid queries and guides users
- **`on_change.reset_fields`** — cleans stale values after parent changes
- **Test in both create and edit modes**

---

## Supported organisms

The schema includes presets for 15+ model organisms:

🐭 Mouse · 🐀 Rat · 🐹 Golden hamster · 🐟 Zebrafish · 🐟 Medaka · 🪰 Fruit fly · 🪱 C. elegans · 🐸 Xenopus · 🐒 Primates (Rhesus, Cynomolgus, Marmoset, Baboon, Vervet) · 🐇 Rabbit · 🐇 Pika · + custom NCBI Taxonomy search

---

## Pre-merge checklist

- [ ] Section/field visible per conditions, API search functional
- [ ] `fdf_output_json` contains expected data
- [ ] `display_mapping` renders data on dataset page
- [ ] DataCite mapping present (`subjects`, `creators`, `relatedIdentifiers`…)
- [ ] Translations updated: `python tools/i18n.py check --locale fr`
- [ ] Linting passes: `ruff check` and `bandit -r ckanext -x ckanext/fair3r/tests`

---

## Translations

User-facing labels, help text, and placeholders are **English-only** in
`fdf_schema.json`. Translations live in sidecar files under `i18n/` (separate
from CKAN Babel). CKAN downloads them via `fair3r update-schema`.

After editing the schema:

```bash
python tools/i18n.py template --locale fr   # add new keys, keep existing translations
python tools/i18n.py check --locale fr      # fail if any key is missing or empty
```

Sidecar keys use stable schema ids, for example
`sections.title.fields.publication_year.help`. If a translation is missing at
runtime, the English string from `fdf_schema.json` is shown.

To add a new locale, create `i18n/<locale>.json` using the same format and ask
the CKAN extension maintainers to add the locale to `SUPPORTED_SCHEMA_LOCALES`.

---

## API health check

A [scheduled GitHub Action](.github/workflows/check-apis.yml) runs
`tools/check_apis.py` daily to make sure every external API listed in the
top-level `apis` block is still reachable. An API only counts as down on a
connection error, timeout, or 5xx response — a 4xx still means the host is
alive. Run it locally with:

```bash
python tools/check_apis.py
```

---

## Schema diagram

[docs/schema-diagram.md](docs/schema-diagram.md) is a Mermaid flowchart of
the whole form: every section (colored by its own `display_mapping.accent_color`),
every field with its type/ontology/vocabulary, the external APIs each field
calls, and the `depends_on` / auto-fill relations between fields. A
[GitHub Action](.github/workflows/update-diagram.yml) regenerates it and opens
a pull request whenever `fdf_schema.json` changes on `main`, so it can't
silently go stale — merge that PR, don't hand-edit the file. Regenerate it
locally with:

```bash
python tools/generate_diagram.py
```

## Documentation site

The developer documentation (this README split into pages, plus reference pages
generated from `fdf_schema.json`: data sources, fields, organism presets, the
diagram) is built by `tools/build_docs.py` and published to GitHub Pages by the
[docs workflow](.github/workflows/docs.yml) on every push to `main` that touches
it. Build it locally with:

```bash
python -m pip install -r requirements-dev.txt
python tools/build_docs.py          # writes _site/, open _site/index.html
```

Page grouping lives in `GUIDE_GROUPS` at the top of the script; the look is in
`docs-site/`. A README section not listed there still gets its own page, under "More".

---

## Changelog

### 2026-10-28 — 3.0.9

- Added the FDF configuration contract, reference validator and failing fixtures to PR CI.
- Added reproducible commit-pinned bundles with provenance and content hashes.
- Relabelled PATO:0001340 as Hermaphrodite and removed free-text `valueURI` mappings from chromosome location, allele identifier and mutation type.
- Updated French translations and documented the remaining CKAN deployment, provenance and converter requirements.

Add an entry here for each significant schema change:

```markdown
## [YYYY-MM-DD]
- Added section XXX
- Added taxon YYYY to organism_presets
- Changed api_by_taxon for allele_search
- Updated display_mapping for section ZZZ
```

## [2026-08-25]
- Added `phenotype_search` field to `sections.disease` — enables searching observable phenotypes and traits via the UPheno ontology, complementing disease modeling with observed characteristics (e.g. weight loss, splenomegaly, motor deficits)
- Added `ols_upheno` API — connects to the UPheno ontology through OLS4 for phenotype lookups

## [2026-08-28]
- Migrated allele search off MouseMine and per-gene lookup endpoints onto the Alliance Genome search API: replaced `mousemine_allele` / `mousemine_allele_bygene` with `alliance_allele_search_mouse`, replaced `alliance_allele_bygene` with `alliance_allele_search_rat` and `alliance_allele_search_danio`, and renamed `alliance_allele_search` to `alliance_allele_search_dmel`; added a new `alliance_allele_search_cel` API for C. elegans
- Removed the unused `eva_allele` and `rgd_rat_allele` APIs
- Added a top-level `xref_catalog` (MGI, RGD, ZFIN, FB, XENBASE, WB, ENS) defining `db`/`label`/`uri` templates and `provider_aliases`, plus an `allele_source_label` per organism preset, to standardize how allele cross-references are resolved and displayed
- Added `uri` links to `mygene` xrefs (NCBI Gene, MGI, RGD, ZFIN, Ensembl, FlyBase, WormBase, Xenbase), an `id_candidates` fallback list for more robust gene ID resolution, and a `provides_chromosome_location` flag
- Added `source_tag` / `dynamic_source_tag` and `xref_from_extra` to allele-search API mappers for consistent source attribution
- Updated `xenbase_mutant_lines` to resolve strains via `gene_search.xref:xenbase` instead of a separate context lookup, and simplified its output mapping to `lineType` / `lineId`
- Updated `sections.genes.allele_search`'s `api_by_taxon` to point to the new per-species Alliance search APIs, with an `api_fallback` to `ensembl_allele` for Xenopus
- Removed remaining "MouseMine" wording from `alliance_allele_search_mouse`'s label and from the `allele_search` field help text (MouseMine is down; mouse allele lookups now go through Alliance Genome only)
- Merged the two `sections.genes` mutation-type fields into one: `mutationType_display` is now a single editable field, visible for every organism, still auto-filled from the allele search when the API provides it (reliable for mouse/rat; most other allele-search APIs never populate it), but the user can now type or correct it manually when it doesn't. Removed the primates-only `mutation_type_free` field
- Added common mutation type examples to `mutationType_display`'s help text (missense_variant, nonsense_variant, frameshift_variant, deletion, insertion, duplication, inversion, splice_site_variant, synonymous_variant, knockout, knock-in, conditional knockout)
- Fixed mutation-type auto-fill in the 5 `alliance_allele_search_*` APIs (mouse, rat, danio, dmel, cel): `alterationType` — used since the Alliance migration — always equals the literal string `"allele"` (or `"allele with one variant"`), it's a category, not a mutation description, so auto-fill was silently wrong for mouse/rat and always empty for the others. `consequenceType`/`geneMutationType` now read `molecularConsequence[0] || variantType[0]` instead, which carries the real value (e.g. `missense_variant`, `stop_gained`, `point_mutation`) when the Alliance API has variant-level data for that allele, and stays empty otherwise (letting the user fill `mutationType_display` manually, as intended)
- Added a `detail_fetch` to the `alliance_allele_search_mouse` / `alliance_allele_search_rat` mappers: after an allele is selected, it calls `https://www.alliancegenome.org/api/allele/{{id}}` and pulls the free-text `mutation_description` note into `geneMutationType`/`consequenceType`, giving mouse and rat a real mutation description instead of relying only on `molecularConsequence`/`variantType` (which the search endpoint often doesn't return for allele-level results)
- Bumped schema version to 3.0.2

## [2026-08-31]
- Added `xref_concept` to `gene_search` (`"Gene"`) and `allele_search` (`"Allele"`) — tags which concept a field's cross-references belong to, so the app can label/group the Gene xrefs (MGI, RGD, ZFIN…) separately from the Allele xrefs (MGI allele page, Alliance…) when both are shown for the same gene/allele row
- Removed `gene_search`'s `output.xref_key: "identifiers"`, superseded by `xref_concept`
- `mutationType_display`'s `bind_to` now reads `"consequenceType || geneMutationType"` instead of just `"geneMutationType"`, so it also picks up the value when only `consequenceType` was populated (e.g. before a `detail_fetch` resolves)
- Fixed the top-level schema `version` field, which was still `3.0.0` while `meta.changelog` had already moved to `3.0.2`
- Fixed `xenopus_line_type` (the Xenbase "Line Type" field) never actually persisting its value: it had a `bind_to` for display but no `output` block of its own, and the `lineType` it was folded into on `genetic_background` wasn't wired to a subject either. It now writes its own `"Line type: $value"` subject with `subjectScheme: "lineType"`, added to the `genes` section's `display_mapping` filter/labels so it shows up on the dataset page
- Removed `allele_search`'s dead `output.obj.geneMutationType: "$mutation_type"` mapping — it referenced a key no API ever populates, and mutation type is now handled entirely by the dedicated `mutationType_display` field
- Bumped schema version to 3.0.3

## [2026-09-01]
- Removed the hardcoded label prefixes (`"Strain: $label"`, `"Gene: $label"`, `"Transgene origin: $label"`, `"Gene locus: $value"`, `"Allele: $label"`, `"Line type: $value"`, `"Mutation type: $value"`) from the `subject` templates across the `strain` and `genes` sections — the raw value is now written as-is, since the dataset page already shows each subject's label from `display_mapping.labels`/`subjectScheme`, so the old prefix just duplicated it
- Gave the Xenopus `genetic_background` field (Xenbase mutant/transgenic line search) its own `xenopusStrainLine` subject scheme instead of reusing the mouse/rat `strain` section's `speciesBackground` scheme; added it to the `genes` section's `display_mapping` filter and labels as "Strain / Line"
- Bumped schema version to 3.0.4

## [2026-09-07]
- Added `array_dedupe_by_taxid` to `mygene`'s mapper: MyGene.info's `ensembl.gene` field can list an Ensembl gene id per species build, so this picks the one matching the result's own taxon (via `taxid_field`), falling back to the expected id prefix per taxid (`prefix_by_taxid`, e.g. `ENSMUSG` for mouse, `ENSRNOG` for rat, `ENSDARG` for zebrafish, `ENSORLG` for medaka, `ENSMAUG` for golden hamster, `FBgn` for fruit fly) when an entry has no usable taxid of its own
- Bumped schema version to 3.0.5

## [2026-09-22]
- Added a `sex` field to the `organism` section, backed by the new `ols_pato` API and a `sex_presets` vocabulary: Female (PATO:0000383) and Male (PATO:0000384) are PATO's biological sex qualities, Both maps to hermaphroditic (PATO:0001340). No "Undetermined" preset — the field is optional, so clearing it already covers that, and PATO obsoleted "unknown sex" (PATO:0001336) with the note "Unknown is not a type of sex" anyway, so there'd be no ontology term to back it
- Extended the `organism` section's `display_mapping` to a `composite` of both `NCBITaxon` and `PATO` subjects, labeled "Species" / "Sex"
- Bumped schema version to 3.0.6

## [2026-10-23]
- Removed the `xenbase_mutant_lines` API and turned `sections.genes.genetic_background` (Xenopus "Strain / Line (Mutant)") into a free-text field: Xenbase now puts a reCAPTCHA in front of the pages the server-side lookup read (`geneAjax.do`, `searchLines.do`), so it always came back empty, and Xenbase publishes no API or download file for its lines. The value is still stored as a `xenopusStrainLine` subject (without a `valueURI`); `xenopus_line_type` is unchanged
- Bumped schema version to 3.0.7
- Switched `sections.disease.disease_search` from the Disease Ontology (`ols_doid`, scheme `DOID`) to the Mondo Disease Ontology (`ols_mondo`, scheme `MONDO`): about three times the terms in OLS4 (rare and genetic diseases from OMIM and Orphanet included), each with cross-references to DOID, OMIM, Orphanet, NCIt and MeSH, and better first hits for common queries (e.g. "Alzheimer disease", "Huntington disease"). `local: "true"` keeps only MONDO's own terms (OLS otherwise mixes in imported HP phenotypes). `DOID` is dropped entirely (no production dataset was saved with it)
- Added `labels` to `sections.disease.display_mapping` (`MONDO` -> "Disease Model", `UPHENO` -> "Phenotype"): ckanext-fair3r's DataCite summary and ckanext-zenodo's record description now take each subject's label from `display_mapping` (`labels`, else the section title) instead of a list written in their code, so phenotypes needed their own label
- `organism_choice`'s placeholder (shown in the search box when "Other" is chosen) now says to search by scientific name: OLS's NCBITaxon search doesn't match common names ("human" only finds viruses, "Homo sapiens" works)
- Bumped schema version to 3.0.8

## [2026-11-02]
- Added `disease_source` (plain `select`: Donor / Parental cell line / Induced, blank by default) to `sections.disease`, stored as a `diseaseSource` subject. No single ontology term cleanly covers this distinction (checked BAO, EFO, NCIT, OBI live via OLS4 — only tangential matches), so it's a controlled choice rather than an ontology-backed field, like `resource_type`/`treatmentprotocol` elsewhere in the schema
- Added `source_tissue_search` (FMA, new `ols_fma` API) and `source_cell_type_search` (Cell Ontology, new `ols_cl` API) as optional fields to `sections.anatomy`, for the tissue/cell type a sample or cell line was originally sourced from, separate from the tissue/organ of interest (`anat_search`, UBERON)
- Added `mutationType_so` ("Mutation Type", right after `allele_search`), a manual ontology search backed by the new `ols_so` API, querying OLS4 for both the Sequence Ontology and NCIT at once (`extra_params.ontology: "so,ncit"`): SO alone has `transgenic`/`transgene` directly but no literal "knockout"/"knock-in" term (its formal equivalents are `null_mutation`/`loss_of_function_variant` and `insertion`), NCIT has the literal `Knock-out`/`Knock-in` terms (confirmed live). Not auto-filled from the allele search like `mutationType_display` (renamed to "Mutation Description" to disambiguate): an `api_search` field's auto-bind only copies raw text into the box without re-running the search, so it wouldn't actually resolve to an ontology term — left as a deliberate manual search
- `mutationType_so`'s `output.tpl.subjectScheme` uses the new `"$scheme"` placeholder instead of a hardcoded `"SO"`, resolved per selected result (SO or NCIT) by a matching `ckanext-fair3r` fix reading OLS4's own `ontology_prefix` — generic for any `obo_ontology`-mapped field searching more than one OLS4 ontology, not special-cased to this field. Known gap: `ckanext-fair3r`'s server-side `_validate_controlled_subjects` still resolves `"$scheme"` to the field's single static `mapper.scheme`, so a submitted NCIT-sourced subject isn't matched by that rule and skips its sanity checks (not a false rejection, just reduced validation coverage). Checked live whether `mutationType_so` was also worth wiring up for cross-references like `disease_search` below: SO's `database_cross_reference` is almost entirely documentation links, not database accessions, and the NCIT terms checked have none at all — not worth it
- Added `xref_concept: "Disease"` and a `detail_fetch` to `sections.disease.disease_search`'s `ols_mondo` mapper: OLS4's lightweight search (`/api/select`) doesn't return a term's cross-references, only its per-term detail endpoint does, so selecting a disease now fetches `https://www.ebi.ac.uk/ols4/api/ontologies/mondo/terms?short_form={{short_form}}` (querying by `short_form` avoids the double-URL-encoded IRI OLS4's "canonical" detail path would otherwise need) and turns its `annotation.database_cross_reference` list into the same kind of cross-reference subjects (`"<Label> Disease"` scheme) that `gene_search`/`allele_search` already produce for MGI/RGD/Ensembl/etc. A matching generic fix in `ckanext-fair3r` (`mapper.xref_from_extra_array`, reusing the existing `xref_catalog` lookup for a whole comma-separated accession list instead of one) makes this work for any field configured the same way. Extended `xref_catalog` with the disease prefixes it resolves (DOID, OMIM, ORPHANET, MESH, NCIT, UMLS, SCTID), mostly via `identifiers.org` (OMIM needs `omim.org/entry/...` directly; SCTID needs a `SNOMEDCT:` prefix identifiers.org expects but Mondo doesn't send)
- Switched `sections.disease`, `sections.anatomy` and `sections.diet`'s `display_mapping` from `list_links` to `composite` (`source: ["subjects"]`, each its own `accent_color`), the same display type `genes`/`organism`/`strain` already use: `list_links` has no notion of `crossRefOf` and no card/"label: value" row, so disease's cross-references each rendered as their own bullet repeating the disease's name, instead of one row with inline badges like gene/allele xrefs. Reordered `sections.disease.fields` (`disease_search` first, before `disease_source`): the repeatable composite display starts a new group each time it sees the section's `subject_scheme` ("MONDO"), so anything meant to land in the same disease's group has to come after it, same ordering `genes` already relies on (`gene_search` first)
- Added `source_tag: "MyGene.info"` to the `mygene` API, so gene search results show a source badge like allele/ontology results already do
- Shortened `mutationType_display`/`mutationType_so`'s `help` text (both were too verbose)
- Schema version bump: see the 2026-11-10 entry (3.1.0)

## [2026-11-10]
- Merged the FDF contract validation (3.0.9: contract, offline validator, regression tests, commit-pinned bundle builder, `Hermaphrodite` label, no `valueURI` for free-text subjects).
- Extended the contract so that it accepts what this release uses: `xref_from_extra_array` is a known `mapper` property, and a `select` option may have a blank `value` (the blank default of `disease_source`).
- Bumped schema version to 3.1.0 (3.0.9 stays the contract validation release).
- Added `apis.<name>.deprecated` (`since`, `replaced_by`, `reason`) to the contract: a retired API stays in the file with its replacement. The validator rejects an unknown or deprecated replacement, a field that still uses a deprecated API, and a source change whose old `mapper.scheme` is not fixed or is shared with a live API. `tools/check_apis.py` reports a deprecated API without failing. No API is deprecated yet, so the schema version is unchanged.

## [2026-11-30]
- Limited `sections.disease.disease_search`'s (MONDO) cross-references to `DOID`, `OMIM`, `ORPHANET` and `MESH` (all named in the consortium's decision): removed `NCIT`, `UMLS` and `SCTID` from `xref_catalog` (the only thing that was surfacing them — the mapper/detail_fetch config is unchanged), per the consortium's decision that a handful of well-known disease databases is enough for resilience, not every cross-reference Mondo happens to carry. Checked live that Mondo's `database_cross_reference` list is alphabetical by prefix, not ranked by importance, so a numeric "first N" truncation was ruled out — it would often drop `OMIM`/`Orphanet` instead of the intended databases
- Added `modelbank_search` ("Model Bank / Source Institution", `ror` API search, optional) to `sections.organism` (Biological Model, always shown, not gated behind an intervention type), so a dataset can record the institution holding a cryopreserved sample or cell line and later be searched by source institution
- Bumped schema version to 3.1.1
- Added the `mousemine_allele_search` API (MouseMine keyword search, `facet_Category=Allele`) and set it as `allele_search`'s `api_fallback` for mouse (10090): results of Alliance come first, MouseMine adds the alleles Alliance cannot find (allele name or nickname such as "Plastic", a strain name, a strain or allele MGI id), alleles already listed are not repeated (same `id`), and a MouseMine failure is skipped without breaking the field. MouseMine had been removed in 2026-08 while it was down; it is only a complement to Alliance now
- `allele_search`'s `help` says what the mouse search accepts and that `^` and HTML tags must not be typed
- Bumped schema version to 3.1.2
- The ontology or database a field searches is no longer written in its label (`Modeled Disease (MONDO)` becomes `Modeled Disease`): the form shows it as a colored badge at the right of the title, from the field's APIs (`source_tag`, else the upper-cased `extra_params.ontology`). A field with several sources (several APIs for an organism, or an API over several ontologies such as `ols_so`'s `so,ncit`) shows one switchable badge per source. Added `source_tag` to `ror` (ROR), `ols_chebi` (ChEBI), `ols_upheno` (uPheno) and `ols_ncbitaxon` (NCBITaxon), whose upper-cased ontology would not be their name. Fixed the French label of `chem_search`, which was the one of another field
- Bumped schema version to 3.1.3
- Added the `mousemine_strain_search` API (MouseMine keyword search, `facet_Category=Strain`) and set it as `strain_search`'s `api_fallback` for mouse (10090): EFO comes first for every organism (`api_by_taxon` now names `ols_efo` for mouse, rat and by default), MouseMine adds the mouse strains of the MGI nomenclature with their MGI identifier (e.g. `C57BL/6JSfdAnu-Ikzf1<plstc>`, `MGI:4442929`), which EFO does not list. A MouseMine failure is skipped without breaking the field. Rat and the other organisms are unchanged
- Bumped schema version to 3.1.4
- `strain_search`'s `help` says that a strain name copied from an MGI page loses the angle brackets MGI writes around its allele (`C57BL/6JSfdAnu-Ikzf1<plstc>` becomes `...Ikzf1plstc`) and then finds nothing in MouseMine, and what to type instead: the start of the name, the allele nickname or its gene. Checked against MouseMine: `C57BL/6JSfdAnu` (16 strains), `Plastic` (4) and `Ikzf1` (4) find strains, the name without brackets finds none
- Bumped schema version to 3.1.5
- The `orcid` API gets a `source_tag` (`ORCID`): the ORCID iD field of the creators and contributors sections had no source badge at the right of its title, the only field searching an API without a `source_tag` nor an ontology to name it by
- Bumped schema version to 3.1.6
- New optional section property `prefill_from_user` (contract, validator and tests; see Repeatable sections): the `creators` and `contributors` sections declare it, so a consumer holding the profile of the signed-in user can fill an empty author in with the name type, the given and family name and the ORCID iD in one click
- Bumped schema version to 3.1.7
- `prefill_from_user` of `creators` and `contributors` also fills the `affiliation`: the ROR (`affiliation_ror`) and name of the employer of the profile when ORCID gives its ROR, else the name typed in the ROR search (`search_profile`, new in the contract) for the person to pick
- Bumped schema version to 3.1.8

## [2026-12-07]
- Added `Mixed sex` (`PATO:0001338`) to `sex_presets`, for a cohort of both sexes: checked live that PATO has no term for "undetermined" sex, which is already covered by leaving the field empty, so no multi-select or extra option was added for that case
- Updated `publisher_name`'s and `publisher_ror`'s `default`/`default_label` to ROR's current registered display name for `03cjqqq10`: checked live against the ROR API, "Institut Clinique de la souris" is now only a historical alias there, not the name a fresh search would show
- Bumped schema version to 3.1.9

---

## Authors & credits

Developed by the [**Phen-ICS**](https://www.phen-ics.cnrs.fr/) platform at the [**IGBMC**](https://www.igbmc.fr/) (Institut de Génétique et de Biologie Moléculaire et Cellulaire), [**CNRS**](https://www.cnrs.fr/).

This repository mixes data and code, each under the license suited to it, declared [REUSE](https://reuse.software/)-style (texts in [LICENSES/](LICENSES/), per-file `SPDX-License-Identifier` — inline for `tools/` and `.github/workflows/`, via [REUSE.toml](REUSE.toml) for `fdf_schema.json`, `i18n/`, and `README.md`, which can't carry a comment header):

- **`fdf_schema.json` and `i18n/`** (the data — schema declarations and translation strings, the main content of this repository) are licensed under [ODbL 1.0](LICENSES/ODbL-1.0.txt), the Open Data Commons Open Database License. Reuse and adaptation are free, including commercially, but any publicly used derivative schema must stay open under ODbL (or a compatible license) — see Section 4.4, Share Alike.
- **Everything else** (`tools/`, `.github/workflows/`, this README) is licensed under [CeCILL-B](LICENSES/CECILL-B.txt), the CNRS/CEA/Inria free software license — attribution-only reuse.

The root [LICENSE](LICENSE) file is a copy of the ODbL text, kept there so GitHub's license detection matches the repository's main content.

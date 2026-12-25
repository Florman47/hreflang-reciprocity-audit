### TL;DR

- Inspect literal HTML language-alternate declarations against a small, explicit group of expected page variants.
- Check unique self-reference pairs and observed return declarations while keeping missing target observations uncertain.
- Preserve duplicate attributes, conflicting language targets and unsupported declarations as review evidence.
- Run the fictional multilingual fixture before collecting source bytes with your own service access.

A language-alternate declaration describes a relationship between pages. Reading only one page cannot establish whether its counterpart declares the return relationship or even supplied accepted evidence for inspection.

This repository compares those declarations across an explicit group. It retains the literal source fields and reports which relationships were observed, missing from an inspected counterpart or impossible to evaluate from the available inputs.

The optional reader uses [Nstdata Crawl's Python SDK](https://docs.nstdata.io/docs/sdks/python/overview) to request raw page data. Local code parses the supplied HTML and builds the relationship report. The included Meadow pages are original fictional variants, not live international search results.

## Inspect a four-variant example

The offline group names English, French, German and Spanish URLs.

Use Python 3.10 or later and run this command from the repository root:

```bash
python3 audit.py demo --out runs/demo
```

The observed result is:

```text
{"mode": "demo", "pages": 4, "page_states": {"checked": 3, "needs_review": 1}, "declaration_issues": 3, "relations": {"reciprocal": 5, "missing_reciprocal": 2, "needs_review": 3}}
Report: runs/demo/report.md
```

Open the committed [relationship table](examples/demo/report.md) and [full report](examples/demo/report.json). The French fixture omits its return declaration to English. The German fixture includes two conflicting French targets. The Spanish observation represents a failed request, so its declarations remain unknown.

Those cases intentionally produce different states. A failed Spanish observation does not prove that its return declaration is absent. The demo exits with `0` after completing its deliberate review workflow; normal audits return `2` when review conditions remain.

## Supply the expected variant group explicitly

[group.json](group.json) maps each expected source URL to the language code you intend that page to represent.

The group accepts one to 20 distinct URLs with distinct expected language codes. The mapping is user-supplied context, rather than language detection or a claim that a page has been translated correctly. Keep it small enough to inspect against the source site.

Google's [localized-version guidelines](https://developers.google.com/search/docs/specialty/international/localized-versions) describe self-references, fully qualified alternate URLs and return relationships. This tool implements a narrow HTML-declaration check informed by those guidelines. It does not predict whether Google will index a page, select a canonical or display a particular language version.

The code checks a supported literal tag shape and compares codes case-insensitively. It does not validate language or region subtags against registries. A shape-compatible value can still be unsuitable for a production search configuration, so review the actual code choice separately.

`x-default` is admitted as an optional literal declaration. It does not establish that the target is an appropriate fallback experience. The group still needs the ordinary expected language for each source page being evaluated.

## Admit declarations without concealing ambiguity

The HTML parser inspects `link` elements that declare both `alternate` and `hreflang` within the explicit head region.

The report retains each declaration's source line, language value, href, head membership and duplicate-attribute flag. The parser tolerates valueless attributes by recording a review condition instead of treating them as valid strings.

A declaration needs a supported nonempty language shape and a fully qualified HTTP(S) URL without embedded credentials or a fragment. Relative targets are not silently resolved. Duplicate `rel`, `href` or `hreflang` attributes produce a review item.

Multiple declarations for one case-insensitive language code are ambiguous, even when their target strings happen to agree. No unique pair is admitted for that code. This policy makes duplicate template output visible rather than selecting the last value.

The parser is based on Python's [HTMLParser interface](https://docs.python.org/3.12/library/html.parser.html). It reads returned text; it does not execute scripts or reproduce the browser's complete HTML tree-building algorithm. An explicit body start ends the inspected head region, including when its closing tag was omitted.

## Evaluate self-references and return pairs separately

A source satisfies its local self-reference check only when its unique expected-language pair points to its exact configured URL. Every other expected variant must also have its configured unique language-to-URL pair; self-only pages therefore cannot pass as a complete group.

The group uses exact URL strings. The tool does not infer canonical equivalents, merge trailing-slash variants or follow redirects to decide that two URLs identify the same page. Supply final, direct-return source URLs and use a consistent expected inventory.

For each admitted pair, the audit examines the named target within the group. A target outside the supplied group becomes `needs_review`. An expected target without accepted HTML also becomes `needs_review`. Neither case establishes a missing return tag.

When the counterpart was inspected, its unique pair for the source's expected language must point back to that source. Otherwise the relation becomes `missing_reciprocal` with the reason `return_pair_not_uniquely_observed`. A conflicting duplicate can therefore prevent a unique return pair from being established.

The audit also reports a declaration whose language disagrees with the configured expected language of its target. These are consistency checks against the supplied group; they do not determine the language of the target's text.

## Keep declaration evidence tied to accepted source bytes

The manifest identifies the page observation and the local HTML file used for each comparison.

[fixtures/pages.json](fixtures/pages.json) records URL, timestamp, format, task status, success, target HTTP status and truncation state. The loader accepts only completed successful observations with known 2xx status, explicit non-truncation and a nonempty UTF-8 HTML body.

A source file must remain inside the manifest directory. The manifest and each body have a 2 MiB limit, and a manifest contains at most 20 distinct source URLs. Missing files, unknown metadata and unsuccessful observations remain unavailable evidence.

The input is only the supplied HTML channel. HTTP `Link` headers, XML sitemaps, script-inserted declarations and search-engine processing are outside the report. `checked` means this local parser inspected an accepted body, not that the language relationship is correct in every system.

## Audit another saved group

Saved-input mode lets you rerun the same relationship decisions without another service request.

The following command uses the deliberate fixture issues and returns `2` while preserving its reports:

```bash
python3 audit.py audit --manifest fixtures/pages.json --group group.json --out runs/recheck
```

Each run needs a new output directory. The Markdown table uses page numbers from the group file, while JSON preserves exact URLs, literal declarations, admitted pairs and issue reasons. Keep the group file with the observation set so a later reviewer can reconstruct the expected relationships.

## Collect original HTML through the optional reader

Live collection needs the pinned SDK, your own Crawl API access and approved source pages.

The dependency installation, local fixture and real installed SDK HTTP contract were executed. Authenticated service collection has not been executed for this article. These environment commands are for macOS and Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Edit [urls.txt](urls.txt) and `group.json`, then export `NSTDATA_API_TOKEN` in the same terminal. The program does not load `.env` automatically. Its request format is `rawData`, so head declarations are inspected in returned source bytes rather than assuming a cleaned content extract retained them.

The following command uses the live service and account credits. It remains unverified with valid credentials; start with one approved page and inspect the returned source before expanding the group:

```bash
python collect.py --urls urls.txt --out captures/variants
python audit.py audit --manifest captures/variants/pages.json --group group.json --out runs/variants
```

The [SDK content and reference guide](https://github.com/nstdata-ai/crawl-py/blob/main/docs/guide.md) explains raw byte results and deferred storage reads. The collector decodes supported UTF-8 source, reads references inside the open client and records safe error categories. It does not claim that raw data necessarily represents every script-generated declaration.

## Test the uncertain cases before changing templates

The tests exercise source parsing, duplicate handling, uncertain counterparts and SDK transport.

```bash
python -m unittest discover -s tests -v
```

Local HTTP checks use fictional responses and a dummy token; they need loopback-port permission but no production credential. Review the literal declarations and expected mapping before editing templates. A report finding is evidence for investigation, rather than an automatic instruction to remove a language variant.

## FAQ

**Q: Does a reciprocal result guarantee indexing or ranking?**

No. It establishes only the documented literal relationships within the accepted supplied group.

**Q: Does the program detect the page's actual language?**

No. Expected languages come from your group file, and observed codes come from declarations.

**Q: Why is an unavailable counterpart not marked missing reciprocal?**

Its source declarations were not inspected successfully. The relationship remains uncertain.

**Q: Are duplicate language declarations accepted when their URLs agree?**

No. This example requires one unique declaration per code and keeps duplicates visible for review.

**Q: Are sitemap and HTTP-header declarations included?**

No. The supplied HTML head is the only declaration channel inspected by this tool.

**Q: Can the original demonstration run without service access?**

Yes. The fictional HTML, expected group and committed reports are included locally.

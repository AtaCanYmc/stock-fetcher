"""Render the checked-in GitHub Pages reference from repository Markdown."""

import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
SITE_URL = "https://atacanymc.github.io/stock-fetcher/"
REPOSITORY = "https://github.com/AtaCanYmc/stock-fetcher"
GUIDES = {
    "cli_manual": (
        "CLI manual",
        "Search commands, output formats, and download examples.",
    ),
    "api_keys_guide": (
        "Provider access",
        "Provider credentials, public access, and web fallback.",
    ),
    "mcp_manual": (
        "MCP manual",
        "Configure the stdio server and use structured image search.",
    ),
    "provider_plugins": (
        "Provider plugins",
        "Package a scraper or API client as a stock-fetcher plugin.",
    ),
    "public_api": (
        "Public API and compatibility",
        "Supported SDK interfaces, cursor behavior, and compatibility policy.",
    ),
}
MARKDOWN = MarkdownIt().enable("table")


def slug(title: str) -> str:
    """Build a heading ID compatible with the links in the Markdown guides."""
    return re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")


def render_guide(name: str) -> str:
    """Render one guide and rewrite links to its published neighbors."""
    title, description = GUIDES[name]
    source = (ROOT / "docs" / f"{name}.md").read_text(encoding="utf-8")
    if "## Table of Contents" in source:
        before, after = source.split("## Table of Contents", 1)
        source = before + after.split("\n---\n", 1)[1]
    source = re.sub(
        r"^> \[!(NOTE|TIP|IMPORTANT|WARNING)\] *\n>",
        lambda match: f"> **{match[1].title()}.**",
        source,
        flags=re.M,
    )
    source = source[source.index("# ") :]
    _, _, body = source.partition("\n")

    tokens = MARKDOWN.parse(body)
    headings = []
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            heading = tokens[index + 1]
            text = "".join(child.content for child in heading.children or [])
            identifier = slug(text)
            token.attrSet("id", identifier)
            if token.tag == "h2":
                headings.append((identifier, text))
        for child in token.children or []:
            if child.type != "link_open":
                continue
            href = child.attrGet("href")
            if not href:
                continue
            parts = urlsplit(href)
            stem = Path(parts.path).stem
            if not parts.scheme and stem in GUIDES and parts.path.endswith(".md"):
                suffix = f"#{parts.fragment}" if parts.fragment else ""
                child.attrSet("href", f"{stem}.html{suffix}")
            elif parts.path == "../README.md":
                child.attrSet(
                    "href",
                    f"{REPOSITORY}/blob/main/README.md#{parts.fragment}"
                    if parts.fragment
                    else "index.html",
                )
            elif parts.path == "../CONTRIBUTING.md":
                child.attrSet(
                    "href", f"{REPOSITORY}/blob/main/CONTRIBUTING.md#{parts.fragment}"
                )

    content = MARKDOWN.renderer.render(tokens, MARKDOWN.options, {})
    content = (
        content.replace(
            "<table>",
            '<div class="table-wrap" tabindex="0" role="region" aria-label="Reference table"><table class="doc-table">',
        )
        .replace("</table>", "</table></div>")
        .replace("<pre>", '<pre tabindex="0">')
    )
    current_page = ' aria-current="page"'
    guide_links = "\n".join(
        f'          <a href="{key}.html"{current_page if key == name else ""}>{escape(label)}</a>'
        for key, (label, _) in GUIDES.items()
    )
    section_links = "\n".join(
        f'          <a href="#{identifier}">{escape(heading)}</a>'
        for identifier, heading in headings
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#f4efe5">
  <meta name="description" content="{escape(description)}">
  <title>{escape(title)} | stock-fetcher</title>
  <link rel="canonical" href="{SITE_URL}{name}.html">
  <link rel="icon" type="image/png" href="assets/logo.png">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <a class="skip-link" href="#content">Skip to content</a>
  <header class="header-nav">
    <div class="nav-container">
      <a href="index.html" class="nav-brand"><span class="brand-mark" aria-hidden="true"></span>stock-fetcher<span class="brand-dot" aria-hidden="true">.</span></a>
      <nav class="desktop-nav" aria-label="Main navigation">
        <a href="index.html#capabilities">Providers</a>
        <a href="index.html#gallery">Field example</a>
        <a href="index.html#docs">Documentation</a>
      </nav>
      <div class="nav-actions">
        <a class="nav-github" href="{REPOSITORY}">GitHub <span aria-hidden="true">↗</span></a>
        <a class="button compact-button" href="index.html#install">Install <span aria-hidden="true">↗</span></a>
        <details class="mobile-nav">
          <summary>Menu</summary>
          <nav aria-label="Mobile navigation">
            <a href="index.html#capabilities">Providers</a>
            <a href="index.html#gallery">Field example</a>
            <a href="index.html#docs">Documentation</a>
            <a href="{REPOSITORY}">GitHub</a>
          </nav>
        </details>
      </div>
    </div>
  </header>
  <main class="doc-page" id="content">
    <nav class="doc-breadcrumbs" aria-label="Breadcrumbs">
      <a href="index.html">Home</a><span aria-hidden="true">/</span><a href="index.html#docs">Documentation</a><span aria-hidden="true">/</span><span aria-current="page">{escape(title)}</span>
    </nav>
    <header class="doc-header">
      <h1 class="doc-title">{escape(title)}</h1>
      <p class="doc-lead">{escape(description)}</p>
    </header>
    <div class="doc-layout">
      <aside class="reference-nav">
        <nav aria-label="Guides">
          <h2>Guides</h2>
{guide_links}
        </nav>
        <nav class="reference-sections" aria-label="On this page">
          <h2>On this page</h2>
{section_links}
        </nav>
      </aside>
      <article class="doc-content">
{content.rstrip()}
      </article>
    </div>
  </main>
  <footer class="site-footer">
    <div class="wrap footer-inner">
      <a href="index.html" class="nav-brand"><span class="brand-mark" aria-hidden="true"></span>stock-fetcher<span class="brand-dot" aria-hidden="true">.</span></a>
      <nav aria-label="Footer navigation">
        <a href="{REPOSITORY}">Source code ↗</a>
        <a href="https://pypi.org/project/stock-fetcher/">PyPI ↗</a>
        <a href="{REPOSITORY}/blob/main/LICENSE">Apache 2.0 ↗</a>
      </nav>
    </div>
  </footer>
  <script src="script.js" defer></script>
</body>
</html>
"""


if __name__ == "__main__":
    for guide in GUIDES:
        output = ROOT / "site" / f"{guide}.html"
        output.write_text(render_guide(guide), encoding="utf-8")

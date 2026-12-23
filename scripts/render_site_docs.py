"""Render the checked-in GitHub Pages reference from repository Markdown."""

import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

ROOT = Path(__file__).resolve().parents[1]
SITE_URL = "https://atacanymc.github.io/stock-fetcher/"
REPOSITORY = "https://github.com/AtaCanYmc/stock-fetcher"
GUIDES = {
    "python_sdk": (
        "Python SDK",
        "Search from Python, cache results, follow cursors, and handle errors.",
    ),
    "cli_manual": (
        "CLI manual",
        "Commands, flags, output formats, exit codes, and shell recipes.",
    ),
    "api_keys_guide": (
        "API keys",
        "Get provider credentials, configure them, and see what works without one.",
    ),
    "mcp_manual": (
        "MCP manual",
        "Connect Claude Desktop, Cursor, or another client to the image search tool.",
    ),
    "provider_plugins": (
        "Provider plugins",
        "Add your own image source to the SDK, CLI, and MCP server.",
    ),
    "public_api": (
        "Public API and compatibility",
        "The interfaces covered by the stability policy, and how they behave.",
    ),
}


def highlight_code(code: str, language: str, _attrs: str) -> str:
    """Highlight a fenced block, leaving unknown languages as plain text."""
    try:
        lexer = get_lexer_by_name(language)
    except ClassNotFound:
        return escape(code)
    return highlight(code, lexer, HtmlFormatter(nowrap=True))


MARKDOWN = MarkdownIt("commonmark", {"highlight": highlight_code}).enable("table")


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
    names = list(GUIDES)
    position = names.index(name)
    pager = "\n".join(
        f'        <a href="{names[index]}.html"><span>{label}</span>{escape(GUIDES[names[index]][0])}</a>'
        for index, label in ((position - 1, "Previous"), (position + 1, "Next"))
        if 0 <= index < len(names)
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#ffffff">
  <meta name="description" content="{escape(description)}">
  <title>{escape(title)} | stock-fetcher</title>
  <link rel="canonical" href="{SITE_URL}{name}.html">
  <link rel="icon" type="image/png" href="assets/icon.png">
  <link rel="stylesheet" href="style.css">
  <meta property="og:site_name" content="stock-fetcher">
  <meta property="og:title" content="{escape(title)} | stock-fetcher">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{SITE_URL}{name}.html">
  <meta property="og:image" content="{SITE_URL}assets/social-card.jpg">
  <meta name="twitter:card" content="summary_large_image">
</head>
<body>
  <a class="skip-link" href="#content">Skip to content</a>
  <header class="site-header">
    <div class="wrap header-inner">
      <a href="index.html" class="brand"><img src="assets/icon.png" width="28" height="28" alt="">stock-fetcher</a>
      <nav class="desktop-nav" aria-label="Main navigation">
        <a href="index.html#providers">Providers</a>
        <a href="index.html#interfaces">Interfaces</a>
        <a href="index.html#docs">Docs</a>
        <a href="{REPOSITORY}">GitHub</a>
      </nav>
      <a class="button" href="index.html#install">Install</a>
      <details class="mobile-nav">
        <summary>Menu</summary>
        <nav aria-label="Mobile navigation">
          <a href="index.html#providers">Providers</a>
          <a href="index.html#interfaces">Interfaces</a>
          <a href="index.html#docs">Docs</a>
          <a href="{REPOSITORY}">GitHub</a>
        </nav>
      </details>
    </div>
  </header>
  <div class="wrap doc-layout">
    <aside class="doc-nav">
      <nav aria-label="Guides">
        <h2>Guides</h2>
{guide_links}
      </nav>
    </aside>
    <main id="content">
      <header class="doc-header">
        <h1>{escape(title)}</h1>
        <p>{escape(description)}</p>
      </header>
      <details class="doc-sections" open>
        <summary>On this page</summary>
        <nav aria-label="On this page">
{section_links}
        </nav>
      </details>
      <article class="doc-content">
{content.rstrip()}
      </article>
      <nav class="doc-pager" aria-label="More guides">
{pager}
      </nav>
      <p class="doc-edit"><a href="{REPOSITORY}/blob/main/docs/{name}.md">View this guide on GitHub</a></p>
    </main>
  </div>
  <footer class="site-footer">
    <div class="wrap footer-inner">
      <p>stock-fetcher is open source under Apache 2.0. Images keep their own licenses.</p>
      <nav aria-label="Footer navigation">
        <a href="{REPOSITORY}">Source code</a>
        <a href="https://pypi.org/project/stock-fetcher/">PyPI</a>
        <a href="{REPOSITORY}/releases">Releases</a>
        <a href="{REPOSITORY}/blob/main/SECURITY.md">Security</a>
      </nav>
    </div>
  </footer>
  <p id="copy-status" class="sr-only" role="status"></p>
  <script src="script.js" defer></script>
</body>
</html>
"""


if __name__ == "__main__":
    for guide in GUIDES:
        output = ROOT / "site" / f"{guide}.html"
        output.write_text(render_guide(guide), encoding="utf-8")

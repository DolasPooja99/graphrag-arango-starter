"""Render blog/CODE_AND_OUTPUT_COMPARISON.md to a standalone styled HTML page.

Run as:    uv run python -m src.build_html
Writes:    blog/CODE_AND_OUTPUT_COMPARISON.html  (single file, embeds CSS + chart inline)
"""
from __future__ import annotations

import base64
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
BLOG = ROOT / "blog"

CSS = """
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
       max-width: 920px; margin: 2rem auto; padding: 0 1.5rem; color: #1f2937;
       line-height: 1.6; background: #fafafa; }
h1 { color: #111827; border-bottom: 3px solid #3b82f6; padding-bottom: .5rem; }
h2 { color: #1f2937; margin-top: 2.5rem; border-left: 4px solid #10b981; padding-left: .75rem; }
h3 { color: #374151; margin-top: 1.8rem; }
table { border-collapse: collapse; width: 100%; margin: 1rem 0;
        background: white; box-shadow: 0 1px 3px rgba(0,0,0,0.07); border-radius: 6px;
        overflow: hidden; }
th { background: #1f2937; color: white; padding: .6rem .8rem; text-align: left; }
td { padding: .5rem .8rem; border-top: 1px solid #e5e7eb; }
tr:hover { background: #f9fafb; }
code { background: #f3f4f6; padding: 2px 6px; border-radius: 3px; font-size: .9em;
       color: #be185d; }
pre { background: #1e293b; color: #e2e8f0; padding: 1rem 1.25rem; border-radius: 8px;
      overflow-x: auto; font-size: .87em; line-height: 1.5; }
pre code { background: transparent; color: inherit; padding: 0; }
blockquote { border-left: 4px solid #f59e0b; background: #fffbeb; margin: 1.5rem 0;
             padding: 1rem 1.25rem; border-radius: 0 6px 6px 0; font-style: italic; }
.chart { text-align: center; margin: 2rem 0; }
.chart img { max-width: 100%; border-radius: 8px; box-shadow: 0 2px 12px rgba(0,0,0,0.1); }
.tag-ok  { color: #059669; font-weight: bold; }
.tag-miss { color: #dc2626; font-weight: bold; }
"""

md_path = BLOG / "CODE_AND_OUTPUT_COMPARISON.md"
chart_path = BLOG / "comparison_chart.png"
out_path = BLOG / "CODE_AND_OUTPUT_COMPARISON.html"

md_text = md_path.read_text()
md_text = md_text.replace(" OK ", ' <span class="tag-ok">OK</span> ')
md_text = md_text.replace(" MISS ", ' <span class="tag-miss">MISS</span> ')

body_html = markdown.markdown(md_text, extensions=["tables", "fenced_code", "codehilite"])

# Inline the chart so the HTML is a single self-contained file
if chart_path.exists():
    b64 = base64.b64encode(chart_path.read_bytes()).decode()
    chart_block = f'<div class="chart"><img alt="Retriever comparison chart" src="data:image/png;base64,{b64}"></div>'
    # insert after the first <h1> (TL;DR)
    pos = body_html.find("</h1>") + len("</h1>")
    body_html = body_html[:pos] + "\n" + chart_block + "\n" + body_html[pos:]

html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>GraphRAG on ArangoDB — Code & Output Comparison</title>
<style>{CSS}</style>
</head>
<body>
{body_html}
</body>
</html>"""

out_path.write_text(html)
print(f"Wrote {out_path.relative_to(ROOT)} ({out_path.stat().st_size // 1024} KB)")

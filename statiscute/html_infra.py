"""To HTML buffer: collect text, tables and figures, write ONE self-contained page."""

import base64
import mimetypes
from html import escape
from io import BytesIO
from pathlib import Path
from time import strftime
from typing import Any, BinaryIO, TextIO

from tabulate import tabulate


class IOBuffer(TextIO):
    """Text sink that also remembers where tables and figures belong."""

    def __init__(self) -> None:
        self.blocks: list[tuple[str, Any]] = []  # ("text" | "html" | "image", payload)
        self._current = ""

    @property
    def name(self) -> str | Any:
        return "IOBuffer::memory"

    def close(self) -> None:
        pass

    @property
    def closed(self) -> bool:
        return False

    @property
    def buffer(self) -> BinaryIO:
        return BytesIO(self._current.encode())

    @property
    def encoding(self) -> str:
        return "utf-8"

    @property
    def errors(self) -> str | None:
        return None

    def reset(self) -> None:
        self.blocks.clear()
        self._current = ""

    def write(self, text: str) -> int:
        self._current += text
        return len(text)

    def flush(self) -> None:
        """Close the current text chunk (blank chunks are dropped)."""
        if self._current.strip():
            self.blocks.append(("text", self._current))
        self._current = ""

    def add_html(self, markup: str) -> None:
        self.flush()
        self.blocks.append(("html", markup))

    def add_table(self, rows, headers, title: str = "") -> None:
        heading = f"<h2>{escape(title)}</h2>" if title else ""
        self.add_html(heading + tabulate(rows, headers, tablefmt="html"))  # "html" escapes cells

    def add_image(self, path: Path, caption: str = "") -> None:
        self.flush()
        self.blocks.append(("image", (Path(path), caption)))


default_buffer = IOBuffer()

STYLE = """
:root {
  color-scheme: light dark;
  --bg: #f6f7f9; --card: #ffffff; --fg: #1f2328; --muted: #656d76; --line: #d8dde3;
}
@media (prefers-color-scheme: dark) {
  :root { --bg: #0f1216; --card: #171b21; --fg: #e6e9ee; --muted: #98a1ad; --line: #2b323b; }
}
* { box-sizing: border-box; }
body {
  margin: 0; padding: 1rem;
  background: var(--bg); color: var(--fg);
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
main { max-width: 56rem; margin: 0 auto; display: grid; gap: 1rem; }
h1 { margin: 0; font-size: 1.4rem; }
h2 { margin: 0 0 .75rem; font-size: 1rem; color: var(--muted); }
.meta { margin: .15rem 0 0; color: var(--muted); font-size: .85rem; }
.card {
  background: var(--card); border: 1px solid var(--line); border-radius: 12px;
  padding: 1rem; overflow-x: auto; -webkit-overflow-scrolling: touch;
}
pre {
  margin: 0; white-space: pre; font-size: .85rem; line-height: 1.4;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "DejaVu Sans Mono", monospace;
}
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
th, td {
  padding: .45rem .75rem; border-bottom: 1px solid var(--line);
  white-space: nowrap; text-align: left;
}
th { color: var(--muted); font-weight: 600; }
tbody tr:last-child td { border-bottom: 0; }
figure { margin: 0; }
img { display: block; max-width: 100%; height: auto; border-radius: 8px; background: #fff; }
figcaption { margin-top: .5rem; color: var(--muted); font-size: .85rem; }
@media (max-width: 480px) {
  body { padding: .5rem; }
  .card { padding: .75rem; border-radius: 10px; }
}
"""


def _figure(path: Path, caption: str) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    alt = escape(caption or path.stem, quote=True)
    path.unlink(True)
    cap = f"<figcaption>{escape(caption)}</figcaption>" if caption else ""
    return f'<figure><img src="data:{mime};base64,{data}" alt="{alt}">{cap}</figure>'


def renderer(target: str) -> None:
    default_buffer.flush()
    cards = []
    for kind, payload in default_buffer.blocks:
        if kind == "text":
            body = f"<pre>{escape(payload)}</pre>"
        elif kind == "image":
            body = _figure(*payload)
        else:
            body = payload
        cards.append(f'<section class="card">{body}</section>')
    joined = "\n".join(cards)

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Statiscute :: Frequency</title>
<style>{STYLE}</style>
</head>
<body>
<main>
<header>
<h1>Frequency report</h1>
<p class="meta">Generated {strftime("%Y-%m-%d %H:%M")}</p>
</header>
{joined}
</main>
</body>
</html>
"""
    out = Path(target)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
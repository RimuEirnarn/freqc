from math import ceil
from pathlib import Path
from sys import stdout

from tabulate import tabulate

from .html_infra import default_buffer

DEFAULT_STYLE = "simple_outline"
HTML_STYLE = "outline"
config = {
    "to_html": False,
    "buffer": stdout,
    "format": DEFAULT_STYLE
}


def push_image(path: Path, caption: str = ""):
    default_buffer.add_image(path, caption)

def render_table(title: str, rows, headers):
    if config["buffer"] is default_buffer:      # --html mode: real <table>
        default_buffer.add_table(rows, headers, title)
    else:                                       # terminal: same output as before
        render(f"\n{title}")
        render(tabulate(rows, headers, tablefmt=DEFAULT_STYLE))

def render(*text, sep=" ", end="\n", flush=False):
    final = sep.join(str(x) for x in text) + end
    config['buffer'].write(final)
    if flush:
        config['buffer'].flush()

def ceiling(numbers: list[int]) -> int:
    """Smallest multiple of 10 that is >= the largest value (93 -> 100)."""
    return ceil(numbers[-1] / 10) * 10
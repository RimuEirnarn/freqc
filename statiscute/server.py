"""Statiscute web front-end.

Run from the project root (the package uses relative imports):

    python -m statisticute.server [--host 127.0.0.1] [--port 5000]

GET  /            dataset entry page (grid whose size can be changed in place)
POST /api/report  body: JSON list[int]  ->  self-contained HTML report
"""

import matplotlib
import werkzeug.middleware.proxy_fix

matplotlib.use("Agg")  # headless backend; must be selected before pyplot is imported

import tempfile
from pathlib import Path
from threading import Lock

from argh import dispatch_command
from flask import Flask, Response, jsonify, request, render_template_string

from .frequency_table import build_report
from .html_infra import default_buffer, renderer
from .utility import DEFAULT_STYLE, ceiling, config

MIN_VALUES = 2
MAX_VALUES = 2000
MAX_ABS = 1_000_000

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024  # a list[int] never needs more

# The report code keeps module-level state (config, default_buffer, pyplot),
# and Flask's dev server is threaded, so reports are built one at a time.
_lock = Lock()


def parse_numbers(payload) -> list[int]:
    """Validate the request body; return the values sorted ascending.

    Accepts a bare list, or the CLI dataset shape {"dataset": [...], "ocr_type": -1}.
    ocr_type is ignored here; it only matters to the CLI.
    """
    if isinstance(payload, dict):
        payload = payload.get("dataset")
    if not isinstance(payload, list):
        raise ValueError('Send a JSON array of integers, or {"dataset": [...]}.')
    if not MIN_VALUES <= len(payload) <= MAX_VALUES:
        raise ValueError(f"Send between {MIN_VALUES} and {MAX_VALUES} values.")
    numbers: list[int] = []
    for x in payload:
        # a JSON `number` can arrive as 45.0; accept it when it is a whole number
        if isinstance(x, float) and x.is_integer():
            x = int(x)
        # bool is a subclass of int in Python, so reject it explicitly
        if isinstance(x, bool) or not isinstance(x, int) or abs(x) > MAX_ABS:
            raise ValueError(
                f"Every value must be a whole number between -{MAX_ABS} and {MAX_ABS}."
            )
        numbers.append(x)
    if min(numbers) == max(numbers):
        raise ValueError(
            "All values are identical, so there is nothing to group into classes."
        )
    return sorted(numbers)

def build_html(numbers: list[int]) -> str:
    with _lock:
        default_buffer.reset()
        config["buffer"] = default_buffer
        config["format"] = DEFAULT_STYLE
        build_report(numbers, ceiling(numbers))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "report.html"
            renderer(str(target))
            return target.read_text(encoding="utf-8")


@app.get("/")
def index():
    return render_template_string(PAGE)


@app.post("/api/report")
def api_report():
    try:
        numbers = parse_numbers(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    try:
        html = build_html(numbers)
    except Exception:
        app.logger.exception("report failed")
        return jsonify(error="Could not build the report for this dataset."), 500
    return Response(html, mimetype="text/html")


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Statiscute :: Dataset</title>
<style>
:root{color-scheme:light dark;--bg:#f6f7f9;--card:#fff;--fg:#1f2328;--muted:#656d76;--line:#d8dde3;--accent:#2563eb;--bad:#d1242f}
@media(prefers-color-scheme:dark){:root{--bg:#0f1216;--card:#171b21;--fg:#e6e9ee;--muted:#98a1ad;--line:#2b323b;--accent:#5b9dff;--bad:#ff7b72}}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;padding:1rem;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:56rem;margin:0 auto;display:grid;gap:1rem}
h1{margin:0;font-size:1.4rem}
.meta{margin:.15rem 0 0;color:var(--muted);font-size:.85rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:1rem}
.bar{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;margin-bottom:.75rem}
.spacer{flex:1}
button,.btn{font:inherit;padding:.45rem .9rem;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--fg);cursor:pointer;text-decoration:none}
button.primary{background:var(--accent);border-color:var(--accent);color:#fff}
button:disabled{opacity:.6;cursor:wait}
.stepper{display:flex;align-items:center;gap:.25rem}
.stepper input{width:5rem;text-align:center}
input{font:inherit;color:var(--fg);background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:.4rem .5rem;min-width:0}
input:focus-visible,button:focus-visible,.btn:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
input.bad{border-color:var(--bad);outline-color:var(--bad)}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(4.5rem,1fr));gap:.4rem}
#grid input{width:100%;text-align:center;font-variant-numeric:tabular-nums}
#status{margin:.75rem 0 0;color:var(--muted);font-size:.9rem;min-height:1.4em}
#status.err{color:var(--bad)}
iframe{display:block;width:100%;border:0;border-radius:8px;background:var(--bg)}
@media(max-width:480px){body{padding:.5rem}.card{padding:.75rem}}
</style>
</head>
<body>
<main>
  <header>
    <h1>Statiscute</h1>
    <p class="meta">Fill in the dataset, then build the frequency report. Blank cells are ignored; shrinking removes cells from the end; pasting a list fills from the cell you paste into.</p>
  </header>

  <section class="card">
    <div class="bar">
      <div class="stepper">
        <button type="button" id="minus" aria-label="Fewer cells">&minus;</button>
        <input id="size" type="number" min="2" max="2000" inputmode="numeric" aria-label="Number of cells">
        <button type="button" id="plus" aria-label="More cells">+</button>
      </div>
      <span class="meta">cells</span>
      <span class="spacer"></span>
      <button type="button" id="upload">Upload JSON</button>
      <input type="file" id="file" accept="application/json,.json" hidden>
      <button type="button" id="sample">Sample</button>
      <button type="button" id="clear">Clear</button>
      <button type="button" id="build" class="primary">Build report</button>
    </div>
    <div id="grid"></div>
    <p id="status" role="status" aria-live="polite"></p>
  </section>

  <section class="card" id="result" hidden>
    <div class="bar">
      <strong>Report</strong>
      <span class="spacer"></span>
      <a class="btn" id="download" download="frequency-report.html">Download .html</a>
    </div>
    <iframe id="frame" title="Frequency report" sandbox="allow-same-origin"></iframe>
  </section>
</main>

<script>
const BASE_PATH = {{ request.script_root | tojson }};
const MIN = 2, MAX = 2000, INT = /^-?\d+$/;
const SAMPLE = [
  45,52,67,71,58,63,75,80,69,55, 62,73,77,81,59,64,68,72,85,90,
  48,53,61,66,74,79,83,57,65,70, 76,82,88,91,54,60,67,71,78,84,
  49,56,63,69,75,80,86,92,58,62, 70,73,77,81,87,93,55,64,68,74
];
const $ = id => document.getElementById(id);
const fileEl = $("file");
const grid = $("grid"), sizeEl = $("size"), statusEl = $("status"), buildBtn = $("build");
const frame = $("frame"), result = $("result"), dl = $("download");
let blobUrl = null;

const cells = () => [...grid.children];

function setStatus(msg, isErr) {
  statusEl.textContent = msg;
  statusEl.classList.toggle("err", !!isErr);
}

function count() {
  const n = cells().filter(c => c.value.trim() !== "").length;
  setStatus(n + (n === 1 ? " value" : " values"));
}

function makeCell() {
  const el = document.createElement("input");
  el.type = "text";
  el.inputMode = "numeric";
  el.autocomplete = "off";
  el.setAttribute("aria-label", "Value " + (grid.children.length + 1));
  el.addEventListener("input", () => {
    const v = el.value.trim();
    el.classList.toggle("bad", v !== "" && !INT.test(v));
    count();
  });
  el.addEventListener("keydown", e => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const all = cells();
    (all[all.indexOf(el) + 1] || el).focus();
  });
  el.addEventListener("paste", onPaste);
  return el;
}

function setSize(n) {
  n = Math.max(MIN, Math.min(MAX, n | 0));
  while (grid.children.length < n) grid.appendChild(makeCell());
  while (grid.children.length > n) grid.lastElementChild.remove();
  sizeEl.value = n;
  count();
}

function onPaste(e) {
  const text = (e.clipboardData || window.clipboardData).getData("text");
  const parts = text.split(/[\s,;]+/).filter(Boolean);
  if (parts.length < 2) return;                 // single value: normal paste
  e.preventDefault();
  const start = cells().indexOf(e.target);
  if (start + parts.length > grid.children.length) setSize(start + parts.length);
  const all = cells();
  parts.forEach((p, i) => {
    const c = all[start + i];
    if (c) { c.value = p; c.dispatchEvent(new Event("input")); }
  });
}

function fit() {
  const d = frame.contentDocument;
  if (!d || !d.documentElement) return;
  frame.style.height = "0";
  frame.style.height = d.documentElement.scrollHeight + "px";
}

function show(html) {
  if (blobUrl) URL.revokeObjectURL(blobUrl);
  blobUrl = URL.createObjectURL(new Blob([html], { type: "text/html" }));
  dl.href = blobUrl;
  frame.srcdoc = html;
  result.hidden = false;
  result.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function build() {
  const values = [];
  for (const c of cells()) {
    const v = c.value.trim();
    if (!v) continue;
    if (!INT.test(v)) { c.focus(); return setStatus("\u201c" + v + "\u201d is not a whole number.", true); }
    values.push(parseInt(v, 10));
  }
  if (values.length < MIN) return setStatus("Enter at least " + MIN + " values.", true);

  buildBtn.disabled = true;
  setStatus("Building report\u2026");
  try {
    const res = await fetch(`${BASE_PATH}/api/report`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(values)             // a plain list[int]
    });
    if (!res.ok) {
      let msg = "Server error (" + res.status + ")";
      try { msg = (await res.json()).error || msg; } catch (_) {}
      throw new Error(msg);
    }
    show(await res.text());
    setStatus(values.length + " values \u2192 report ready");
  } catch (err) {
    setStatus(err.message, true);
  } finally {
    buildBtn.disabled = false;
  }
}

function loadDataset(data) {
  const list = Array.isArray(data) ? data : (data && data.dataset);  // bare list or Dataset
  if (!Array.isArray(list)) throw new Error('Expected a JSON array or {"dataset": [...]}.');
  if (list.length < MIN || list.length > MAX)
    throw new Error("Dataset must have " + MIN + "\u2013" + MAX + " values.");
  const i = list.findIndex(x => !Number.isInteger(x));
  if (i !== -1) throw new Error("\u201c" + list[i] + "\u201d is not a whole number.");
  setSize(list.length);                       // grid resizes in place to fit
  cells().forEach((c, k) => { c.value = list[k]; c.classList.remove("bad"); });
  count();
}

$("upload").addEventListener("click", () => fileEl.click());
fileEl.addEventListener("change", async () => {
  const f = fileEl.files[0];
  fileEl.value = "";                          // lets you re-upload the same file
  if (!f) return;
  try {
    loadDataset(JSON.parse(await f.text()));
    setStatus(f.name + " loaded \u2014 review it, then build the report");
  } catch (err) {
    setStatus(err instanceof SyntaxError ? "That file is not valid JSON." : err.message, true);
  }
});
$("minus").addEventListener("click", () => setSize(grid.children.length - 1));
$("plus").addEventListener("click", () => setSize(grid.children.length + 1));
sizeEl.addEventListener("change", () => setSize(parseInt(sizeEl.value, 10)));
$("clear").addEventListener("click", () => {
  cells().forEach(c => { c.value = ""; c.classList.remove("bad"); });
  count();
});
$("sample").addEventListener("click", () => {
  setSize(SAMPLE.length);
  cells().forEach((c, i) => { c.value = SAMPLE[i]; c.classList.remove("bad"); });
  count();
});
buildBtn.addEventListener("click", build);
frame.addEventListener("load", fit);
addEventListener("resize", fit);

setSize(30);
</script>
</body>
</html>
"""


def server(host: str = "127.0.0.1", port: int = 5081, debug: bool = False):
    app.wsgi_app = werkzeug.middleware.proxy_fix.ProxyFix(app.wsgi_app, 1, 1, 1, x_prefix=1)
    app.run(host=host, port=port, debug=debug, threaded=True)


if __name__ == "__main__":
    dispatch_command(server)

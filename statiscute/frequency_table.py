from collections import Counter
from math import log10
from pathlib import Path
from argh import dispatch_command, arg
from matplotlib import pyplot as plt
from time import strftime

from .ocr import use
from .dataset import use_dataset
from .html_infra import default_buffer, renderer   # `media` no longer exists
from .ocr.v2 import init_ocr as init_ocr_2
from .ocr.v1 import init_ocr as init_ocr_1, DEFAULT_CONFIG
from .utility import DEFAULT_STYLE, ceiling, render, render_table, push_image, config

def init_sample() -> tuple[list[tuple[int, ...]], list[int]]:
    values = [
        (45, 52, 67, 71, 58, 63, 75, 80, 69, 55),
        (62, 73, 77, 81, 59, 64, 68, 72, 85, 90),
        (48, 53, 61, 66, 74, 79, 83, 57, 65, 70),
        (76, 82, 88, 91, 54, 60, 67, 71, 78, 84),
        (49, 56, 63, 69, 75, 80, 86, 92, 58, 62),
        (70, 73, 77, 81, 87, 93, 55, 64, 68, 74)
    ]
    numbers = [x for r in values for x in r]
    numbers.sort()
    return values, numbers


def report(numbers: list[int]):
    """Report data"""
    length = len(numbers)
    highest, lowest = numbers[-1], numbers[0]
    distance = highest - lowest
    k = 1 + (3.3 * log10(length))
    class_interval = round(k)
    p = distance / class_interval
    rough_p = round(p)

    render(f"Highest value   : {highest}")
    render(f"Lowest value    : {lowest}")
    render(f"Length          : {length}")
    render(f"Distance        : {distance}")
    render(f"Interval        : {class_interval} ({k=}) (1 + (3.3) * log {length})")
    render(f"Interval width  : {rough_p} ({p=}) ({distance} / {class_interval})\n")  # noqa: E501
    return length, highest, lowest, distance, k, class_interval, p, rough_p


def compute_ranges(n: int, lowest: int, p: int, numbers: list[int]):
    counter = Counter()
    ranges: list[tuple[int, int]] = []
    # while n > lowest:
    #     ranges.append((n-p, n))
    #     n -= p + 1

    while True:
        ranges.append((n - p, n))
        if n - p <= lowest:
            break
        n -= p + 1

    for number in numbers:
        for lo, hi in ranges:
            if number >= lo and hi >= number:
                counter[(lo, hi)] += 1
                break
    return counter, ranges


def report_ranges(n: int, lowest: int, p: int, numbers: list[int]):
    counter, ranges = compute_ranges(n, lowest, p, numbers)
    ranges.reverse()
    for lo, hi in ranges:
        x = f"{lo} — {hi}"
        render(f"{x: <16}: {counter[(lo, hi)]}")
    return counter, ranges

def report_cumulative(counter: Counter, ranges: list[tuple[int, int]], length: int):
    """Table! (cumulative)"""
    basic_header = ("Ranges", "f_abs", "f_rel")
    basic_data = []
    for lo, hi in ranges:
        rd = counter[(lo, hi)]
        basic_data.append((f"{lo} — {hi}", rd, f"{(rd/length)*100:.4f}"))
        #print(basic_data[-1])
    basic_data.append(("Total", length, 100))

    lt_values: list[int] = [0]
    gt_values: list[int] = [length]
    csum_lt = 0
    csum_gt = length
    for lo, hi in ranges:
        rd = counter[(lo, hi)]
        csum_lt += rd
        lt_values.append(csum_lt)
        csum_gt -= rd
        gt_values.append(csum_gt)

    labels = [f"{hi+1}" for lo, hi in ranges]
    labels.insert(0, str(ranges[0][0]))
    # print(len(labels), len(lt_values), len(gt_values))

    # render("\nTable (cumulative)")
    # render(tabulate(basic_data, basic_header, tablefmt="simple_outline"))
    render_table("Table (cumulative)", basic_data, basic_header)
    report_cumulative_lt(counter, ranges, length)
    report_cumulative_gt(counter, ranges, length)

    combined_path = render_combined_cumulative_graph(labels, lt_values, gt_values)

    histfreq = [0]
    histfreq.extend((counter[(lo, hi)] for lo, hi in ranges))
    histlabels = [str(lo - 0.5) for lo, _ in ranges]
    report_histogram(counter, ranges)
    histogram_path = render_frequency_histogram(histlabels, histfreq[1:])
    polygon_path = render_frequency_polygon(counter, ranges)
    render(f"\nGraph (combined cumulative): {combined_path}")
    render(f"\nGraph (histogram): {histogram_path}")
    render(f"\nGraph (polygon path): {polygon_path}")
    return combined_path, histogram_path

def render_frequency_polygon(counter: Counter, ranges: list[tuple[int, int]], overlay_histogram: bool = True) -> Path:
    """Histogram on class boundaries + frequency polygon on class midpoints."""
    target_dir = Path("build")
    target_dir.mkdir(exist_ok=True)
    timestamp = strftime("%H-%M-%S-%Y-%m-%d")
    target_path = target_dir / f"frequency_polygon_{timestamp}.png"

    freqs = [counter[(lo, hi)] for lo, hi in ranges]
    lower_bounds = [lo - 0.5 for lo, _ in ranges]
    edges = [*lower_bounds, ranges[-1][1] + 0.5]          # 30.5, 40.5, ..., 100.5
    width = ranges[0][1] - ranges[0][0] + 1               # class width (10 for 31-40)
    mids = [(lo + hi) / 2 for lo, hi in ranges]           # 35.5, 45.5, ...

    # empty classes at both ends so the polygon touches the x-axis
    xs = [mids[0] - width, *mids, mids[-1] + width]
    ys = [0, *freqs, 0]

    fig, ax = plt.subplots(figsize=(10, 6))
    if overlay_histogram:
        ax.bar(lower_bounds, freqs, width=width, align="edge",
               color="#2ca02c", alpha=0.4, edgecolor="black", label="Histogram")
    ax.plot(xs, ys, marker="o", linewidth=2, color="#d62728", label="Frequency polygon")

    ax.set_xticks(edges)
    ax.set_title("Frequency Polygon")
    ax.set_xlabel("Class boundaries")
    ax.set_ylabel("Frequency")
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    fig.savefig(target_path, dpi=150)
    plt.close(fig)

    push_image(target_path)
    return target_path

def render_cumulative_graph(title: str, labels: list[str], values: list[int], name: str) -> Path:
    """Render a cumulative frequency graph to a PNG file and push it to the media list."""
    target_dir = Path("build")
    target_dir.mkdir(exist_ok=True)
    timestamp = strftime("%H-%M-%S-%Y-%m-%d")
    target_path = target_dir / f"{name}_{timestamp}.png"

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(labels, values, marker="o", linewidth=2, color="#1f77b4")
    ax.set_title(title)
    ax.set_xlabel("Ranges")
    ax.set_ylabel("Cumulative frequency")
    ax.set_ylim(ymin=0)
    ax.grid(True, linestyle="--", alpha=0.4)
    plt.xticks(rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(target_path, dpi=150)
    plt.close(fig)

    push_image(target_path)
    return target_path


def render_combined_cumulative_graph(labels: list[str], lt_values: list[int], gt_values: list[int]) -> Path:
    """Render a combined LT and GT cumulative graph to a PNG file."""
    target_dir = Path("build")
    target_dir.mkdir(exist_ok=True)
    timestamp = strftime("%H-%M-%S-%Y-%m-%d")
    target_path = target_dir / f"combined_cumulative_{timestamp}.png"

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(labels, lt_values, marker="o", linewidth=2, color="#1f77b4", label="LT")
    ax.plot(labels, gt_values, marker="s", linewidth=2, color="#d62728", label="GT")
    ax.set_title("Combined Cumulative Frequency (LT + GT)")
    ax.set_xlabel("Ranges")
    ax.set_ylabel("Cumulative frequency")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()
    plt.xticks(rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(target_path, dpi=150)
    plt.close(fig)

    push_image(target_path)
    return target_path


def render_frequency_histogram(labels: list[str], frequencies: list[int]) -> Path:
    """Render a histogram for the frequency distribution to a PNG file."""
    target_dir = Path("build")
    target_dir.mkdir(exist_ok=True)
    timestamp = strftime("%H-%M-%S-%Y-%m-%d")
    target_path = target_dir / f"frequency_histogram_{timestamp}.png"

    # lower_bounds = [lo - 0.5 for lo, _ in ranges]
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(labels, frequencies, color="#2ca02c", alpha=0.75, edgecolor="black", width=0.8)
    ax.set_title("Frequency Distribution Histogram")
    ax.set_xlabel("Ranges")
    ax.set_ylabel("Frequency")
    ax.grid(True, axis="y", linestyle="--", alpha=0.4)
    plt.xticks(rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(target_path, dpi=150)
    plt.close(fig)

    push_image(target_path)
    return target_path


def report_cumulative_lt(counter: Counter, ranges: list[tuple[int, int]], length: int):
    """Table! (cumulative LT)"""
    
    basic_header = ("Ranges", "Frequency", "Cond?", "Freq Cumulative")
    basic_data = [("", "", f"<{ranges[0][0]}", " = 0")]
    csum = 0
    csum_exp = [0]
    cumulative_values: list[int] = []

    for index, (lo, hi) in enumerate(ranges):
        rd = counter[(lo, hi)]
        csum += rd
        cumulative_values.append(csum)
        csum_exp.append(rd)
        next_cond = hi+1 if index == len(ranges)-1 else ranges[index][1]+1
        exp = " + ".join((str(x) for x in csum_exp)) + f" = {csum}"
        basic_data.append((f"{lo} — {hi}", str(rd), f"<{next_cond}", exp))
    # render("\nTable (CLT)")
    # render(tabulate(basic_data, basic_header, tablefmt='simple_outline'))
    render_table("Table (CLT)", basic_data, basic_header)

    labels = [f"{hi+1}" for lo, hi in ranges]
    graph_path = render_cumulative_graph("Cumulative LT", labels, cumulative_values, "cumulative_lt")
    render(f"\nGraph (CLT): {graph_path}")
    return graph_path

def report_cumulative_gt(counter: Counter, ranges: list[tuple[int, int]], length: int):
    """Table! (cumulative GT)"""
    
    basic_header = ("Ranges", "Frequency", "Cond?", "Freq Cumulative")
    basic_data = [("", "", f">={ranges[0][0]}", f" = {length}")]
    csum = length
    csum_exp = [length]
    cumulative_values: list[int] = []

    for index, (lo, hi) in enumerate(ranges):
        rd = counter[(lo, hi)]
        csum -= rd
        cumulative_values.append(csum)
        csum_exp.append(rd)
        next_cond = hi+1 if index == len(ranges)-1 else ranges[index][1]+1
        exp = " - ".join((str(x) for x in csum_exp)) + f" = {csum}"
        basic_data.append((f"{lo} — {hi}", str(rd), f">={next_cond}", exp))
    # render("\nTable (CGT)")
    # render(tabulate(basic_data, basic_header, tablefmt='simple_outline'))
    render_table("Table (CGT)", basic_data, basic_header)

    labels = [f"{hi+1}" for lo, hi in ranges]
    graph_path = render_cumulative_graph("Cumulative GT", labels, cumulative_values, "cumulative_gt")
    render(f"\nGraph (CGT): {graph_path}")
    return graph_path

def report_histogram(counter: Counter, ranges: list[tuple[int, int]]):
    basic = []
    labels = ("Ranges", "Freq", "Xi", "Lower bound", "Upper bound")
    for lo, hi in ranges:
        basic.append((f"{lo}—{hi}",
                      counter[(lo, hi)],
                      (lo + hi) / 2,
                      lo-0.5,
                      hi+0.5))
    render_table("Histogram Table", basic, labels)

def build_report(numbers: list[int], n: int = 100):
    """Everything after OCR: tables and graphs, written via render()/render_table()."""
    numbers = sorted(numbers)
    cols = min(10, len(numbers))
    rows = [numbers[i:i + cols] for i in range(0, len(numbers), cols)]
    render_table("Dataset", rows, [str(i + 1) for i in range(cols)])
    length, _, lowest, _, _, _, _, rough_p = report(numbers)
    render(f"Using ceiling of {n}:")
    c, r = report_ranges(n, lowest, rough_p, numbers)
    report_cumulative(c, r, length)

@arg("path", help="Path to image")
@arg("-n", help="n value (ceiling value)")
@arg('-N', '--override-n', help="Override N value to accept given parameter")
@arg('--html', '-h', help="Render to HTML")
@arg('--ocr', '-o', help="OCR module", choices=range(1,2))
@arg('--ts-config', help="OCR (Tesseract) arguments")
@arg("--is-dataset", help="Path is a dataset")
def frequency_table(path: str, n: int = 100, html: bool = False, ocr: int = 1, ts_config: str = "", is_dataset: bool = False, override_n: bool = False):
    if html:
        config["buffer"] = default_buffer
        config['format'] = DEFAULT_STYLE
    if not is_dataset:
        _, numbers = use(ocr)(path, ocr_config=ts_config)
    else:
        _, numbers = use_dataset(path)
    # _, sample = init_sample()
    # rows_divs = min(10, len(numbers) // 2)
    # grouped = []
    # for i in range(rows_divs):
    #     x = numbers[i*rows_divs:(i+1)*rows_divs]
    #     if x:
    #         grouped.append(x)
    # render_table("Dataset", grouped[1:], grouped[0])
    # length, _, lowest, _, _, _, _, rough_p = report(numbers)  # noqa: E501
    # render(f"Using ceiling of {n}:")
    # c, r = report_ranges(n, lowest, rough_p, numbers)
    # report_cumulative(c, r, length)
    _n = ceiling(numbers)
    if n < _n and override_n:
        print(f"It seems like current n ({n}) value is less than {_n}. I'm closing my eyes~\nGood luck~")
    if n < _n and not override_n:
        print(f"Whoopsies! {_n} is bigger than {n}! We're using biggest value.")
        n = _n
    build_report(numbers, n)
    
    if html:
        config['buffer'].flush()
        renderer(strftime("build/%H-%M-%S-%Y-%m-%d.html"))

if __name__ == '__main__':
    dispatch_command(frequency_table)

"""Statistics"""

from typing import Iterable
from .typings import number
from bisect import bisect_left, bisect_right

def cast(array: str | tuple[number, ...] | list[number]):
    if isinstance(array, str):
        if "," in array:
            return [float(x) for x in array.split(',')]
        raise TypeError("Not comma-separated")
    if isinstance(array, list) and len(array) == 1:
        return cast(array[0]) # type: ignore
    return array


MEAN_TEMPLATE = """\
Mean
────────────────────────────
n       = {n}
Σx      = {total}
x̄       = Σx / n
        = {total} / {n}
        = {result}
"""

MEDIAN_TEMPLATE = """\
Median
────────────────────────────
n       = {n}
{me}
"""

MED_ODD_TMPL = """\
? n is odd
me      = dataset[(n + 1) / 2]
me      = {result}
"""

MED_EVEN_TMPL = """\
? n is even
me      = (dataset[(n / 2) - 1] + dataset[n / 2]) / 2
me      = {result}
"""

MEDIAN_GROUPED_TEMPLATE = """\
Median (grouped)
────────────────────────────
n       = {n}
Tb      = {lower_limit}
Fk      = {cumulative_freq}
f       = {median_class_freq}
me      = Tb + (n / 2 - Fk) * f
        = {lower_limit} + ({n}/2 - {cumulative_freq}) / {median_class_freq}
        = {result}
"""

def mean(dataset: list[number] | tuple[number, ...]):
    dataset = cast(dataset)
    n = len(dataset)
    total = sum(dataset)
    result = total / n
    print(MEAN_TEMPLATE.format(n=n, total=total, result=result))

def median(dataset: list[number] | tuple[number, ...]):
    dataset = cast(dataset)
    dataset = sorted(dataset)
    # fmt_dataset = ",".join((str(x) for x in dataset)) # type: ignore
    n = len(dataset)
    if n == 0:
        raise ValueError("N is 0, no median for empty data")
    template = MED_ODD_TMPL if n % 2 == 1 else MED_EVEN_TMPL
    result = dataset[n // 2] if n % 2 == 1 else (dataset[(n // 2) - 1] + dataset[n // 2]) / 2
    print(MEDIAN_TEMPLATE.format(n=n, me=template.format(result=result)))

def median_grouped(dataset: list[number] | tuple[number, ...], interval: float = 1.0):
    dataset = cast(dataset)
    dataset = sorted(dataset)
    # fmt_dataset = ",".join((str(x) for x in dataset)) # type: ignore
    n = len(dataset)
    if n == 0:
        raise ValueError("N is 0, no median for empty data")
    
    x = dataset[n // 2]
    i = bisect_left(dataset, x)
    j = bisect_right(dataset, x)
    
    lower_limit = x - interval / 2
    Fk = i
    f = j - i
    result = lower_limit + interval * (n / 2 - Fk) / f
    print(MEDIAN_GROUPED_TEMPLATE.format(n=n, lower_limit=lower_limit, cumulative_freq=Fk, median_class_freq=f, result=result))
from collections import Counter
from math import log10

values = [
    (45, 52, 67, 71, 58, 63, 75, 80, 69, 55),
    (62, 73, 77, 81, 59, 64, 68, 72, 85, 90),
    (48, 53, 61, 66, 74, 79, 83, 57, 65, 70),
    (76, 82, 88, 91, 54, 60, 67, 71, 78, 84),
    (49, 56, 63, 69, 75, 80, 86, 92, 58, 62),
    (70, 73, 77, 81, 87, 93, 55, 64, 68, 74)
]
ranges = []
counter = Counter()
numbers = [x for r in values for x in r]
numbers.sort()
length = len(numbers)
highest, lowest = numbers[-1], numbers[0]
distance = highest - lowest
k = 1 + (3.3 * log10(length))
class_interval = round(k)
p = distance / class_interval
rough_p = round(p)

print(f"Highest value   : {highest}")
print(f"Lowest value    : {lowest}")
print(f"Length          : {length}")
print(f"Distance        : {distance}")
print(f"Interval        : {class_interval} ({k=})")
print(f"Interval Length : {rough_p} {p=} ({distance} / {class_interval})\n")

"""
Constructing highest interval...
100 - p -1
"""

n = 100
while n > lowest:
    ranges.append((n-rough_p, n))
    n -= rough_p + 1

for number in numbers:
    for lo, hi in ranges:
        if number >= lo and hi >= number:
            counter[(lo, hi)] += 1
            break

for lo, hi in ranges:
    x = f"{lo}—{hi}"
    print(f"{x: <16}: {counter[(lo, hi)]}")

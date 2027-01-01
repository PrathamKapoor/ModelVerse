"""Manual WCAG 2.2 AA contrast audit for every ModelVerse RC3 locked token & semantic pair."""
from __future__ import annotations

import json


def rel_lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def ch(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def ratio(fg: str, bg: str) -> float:
    l1, l2 = sorted((rel_lum(fg), rel_lum(bg)), reverse=True)
    return round((l1 + 0.05) / (l2 + 0.05), 2)


PAIRS = [
    ("Ink on canvas", "#171717", "#E2E2E2", 4.5),
    ("Ink on surface", "#171717", "#F5F5F5", 4.5),
    ("Ink on lavender", "#171717", "#DCD0FF", 4.5),
    ("Muted on canvas", "#505056", "#E2E2E2", 4.5),
    ("Muted on surface", "#505056", "#F5F5F5", 4.5),
    ("Kicker on lavender", "#362F4B", "#DCD0FF", 4.5),
    ("White on deep-violet CTA", "#FFFFFF", "#7350C2", 4.5),
    ("White on deep-violet hover", "#FFFFFF", "#5C3DA6", 4.5),
    ("Focus ring deep-violet on canvas", "#7350C2", "#E2E2E2", 3.0),
    ("Focus ring deep-violet on surface", "#7350C2", "#F5F5F5", 3.0),
    ("Semantic OK pill", "#1B633B", "#E1F3E9", 4.5),
    ("Semantic WARN pill", "#734900", "#FDF0D8", 4.5),
    ("Semantic BAD pill", "#991B1B", "#FCE7E7", 4.5),
    ("Semantic UNKNOWN pill", "#4A4A52", "#E9E9EC", 4.5),
    ("Local sidebar nav text on ink", "#E2E2E2", "#171717", 4.5),
    ("Local accent pill text", "#4B2D96", "#DCD0FF", 4.5),
    ("Local notice text on lavender", "#171717", "#DCD0FF", 4.5),
    ("Local error text on soft red", "#892A38", "#FFF0F1", 4.5),
]


def main() -> None:
    results = []
    failed = 0
    for label, fg, bg, minimum in PAIRS:
        cr = ratio(fg, bg)
        ok = cr >= minimum
        if not ok:
            failed += 1
        results.append({"pair": label, "fg": fg, "bg": bg, "ratio": cr, "min": minimum, "pass": ok})
    print(json.dumps({"total": len(results), "failed": failed, "results": results}, indent=2))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

"""Put the generated contribution snake inside a card that matches the profile."""
import os
import re

from stats import OUT, card


def main():
    with open(os.path.join(OUT, "snake-neon.svg"), encoding="utf-8") as handle:
        svg = handle.read()
    root = re.search(r"<svg\b[^>]*>", svg)
    view_box = re.search(r'viewBox="([^"]+)"', root.group(0)).group(1)
    width, height = (float(n) for n in view_box.split()[2:])
    shown = 900
    scaled = shown * height / width
    inner = (f'<svg x="40" y="58" width="{shown}" height="{scaled:.0f}" viewBox="{view_box}">'
             + svg[root.end():])
    card("snake-card.svg", 980, round(scaled) + 70, "Eating my contributions, one day at a time",
         "#00FF88", "#BD00FF", inner.strip(), "Animated snake eating my GitHub contribution graph")


if __name__ == "__main__":
    main()

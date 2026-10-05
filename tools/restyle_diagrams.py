#!/usr/bin/env python3
"""
Restyle diagrams/*.svg into the three-plate press system.

The figures were drawn in the site's old language: teal + amber on a
dark rounded panel, set in JetBrains Mono. That language is gone, so
the figures were the last thing on the page still speaking it — and
rounded cards full of soft-tinted boxes is exactly the look the
redesign is removing.

Rewrites them as printed technical figures:
  - old palette      -> plate 1 / 2 / 3 from tokens.css
  - panel ground     -> transparent, so they sit ON the sheet
  - rounded corners  -> square; a printed sheet has no radii
  - JetBrains Mono   -> IBM Plex Mono
  - one accent only  -> plate 3 is reserved, plate 2 is secondary
  - plus a halftone screen and a plate-3 pass off register

Idempotent: safe to re-run after regenerating a diagram.
Usage:  python3 tools/restyle_diagrams.py [--check]
"""
import re, sys, pathlib

SRC = pathlib.Path(__file__).resolve().parent.parent / "diagrams"

# Artwork, not block diagrams. These are renderings of real objects and
# must never be recoloured: the panel file is both the artwork and the
# source of the drilling coordinates used for the page background.
EXCLUDE = {
    "gateless-gate-panel.svg",
}

PLATE_1      = "#efede6"
PLATE_1_70   = "#b4b1aa"
PLATE_1_50   = "#87847e"
PLATE_1_30   = "#5a5853"
PLATE_1_15   = "#3a3933"
PLATE_2      = "#a4dc30"
PLATE_3      = "#ff7477"
SHEET        = "#16150f"

# Old ink -> new plate. The two old accents collapse onto defined
# roles: amber was the "important" colour, so it becomes plate 3;
# teal was the "supporting" colour, so it becomes plate 1 at 70%.
SOLID = {
    "#c9a050": PLATE_1_50,    # the workhorse label colour -> recedes
    "#e8a835": PLATE_1,       # old emphasis -> emphasis by BRIGHTNESS
    "#e8c060": PLATE_1,
    "#5bc0be": PLATE_1_70,    # old teal -> structure, not a 2nd accent
    "#99dd77": PLATE_2,
    "#ccc":    PLATE_1,
    "#999":    PLATE_1_70,
    "#666":    PLATE_1_50,
    "#555":    PLATE_1_30,
    "#444":    PLATE_1_30,
    "#111":    "none",        # panel ground drops out
    "#050505": "none",
}

RGBA = [
    (re.compile(r"rgba\(232,\s*168,\s*53,\s*([\d.]+)\)"), (239, 237, 230)),
    (re.compile(r"rgba\(91,\s*192,\s*190,\s*([\d.]+)\)"), (239, 237, 230)),
]

# The ink ladder from tokens.css. Arbitrary alphas get snapped onto it.
LADDER = [0.0, 0.15, 0.30, 0.50, 0.70, 1.0]


def snap(a: float) -> float:
    return min(LADDER, key=lambda s: abs(s - a))


def restyle(svg: str) -> str:
    # 1. rgba() accents -> plate colours, alpha snapped to the ladder
    for pat, rgb in RGBA:
        def sub(m):
            a = snap(float(m.group(1)))
            return f"rgba({rgb[0]},{rgb[1]},{rgb[2]},{a:g})"
        svg = pat.sub(sub, svg)

    # 2. solid hex -> plates. Longest first so #ccc doesn't eat #c9a050.
    for old in sorted(SOLID, key=len, reverse=True):
        svg = re.sub(re.escape(old) + r"\b", SOLID[old], svg, flags=re.I)

    # 3. square every corner
    svg = re.sub(r'\srx="[\d.]+"', "", svg)
    svg = re.sub(r'\sry="[\d.]+"', "", svg)

    # 4. mono face follows tokens.css
    svg = svg.replace("'JetBrains Mono', 'Fira Code', monospace",
                      "'IBM Plex Mono', 'SF Mono', monospace")

    # 5. a fill of "none" still needs its stroke to read, and a rect
    #    that was the panel ground should not keep a visible outline
    svg = re.sub(r'<rect x="0" y="0" width="(\d+)" height="(\d+)" fill="none"/>',
                 r'<!-- panel ground removed: the figure sits on the sheet -->',
                 svg)

    svg = fix_entities(svg)

    if "press-screen" not in svg:
        svg = add_press_layers(svg)
    return svg


# HTML named entities are undefined in XML, so every one of these files
# was invalid SVG and failed to render when loaded via <img>. That is
# why the page shipped PNGs of them instead. Pre-existing, not caused by
# the restyle — but it has to be fixed for the SVGs to be usable.
ENTITIES = {
    "&middot;": "\u00b7",
    "&rarr;":   "\u2192",
    "&larr;":   "\u2190",
    "&darr;":   "\u2193",
    "&uarr;":   "\u2191",
    "&harr;":   "\u2194",
    "&infin;":  "\u221e",
    "&times;":  "\u00d7",
    "&plusmn;": "\u00b1",
    "&mdash;":  "\u2014",
    "&ndash;":  "\u2013",
    "&deg;":    "\u00b0",
    "&mu;":     "\u03bc",
    "&Omega;":  "\u03a9",
}


def fix_entities(svg: str) -> str:
    for ent, ch in ENTITIES.items():
        svg = svg.replace(ent, ch)
    return svg


def add_press_layers(svg: str) -> str:
    """Halftone screen + a plate-3 pass landing off register."""
    defs = """  <defs>
    <pattern id="press-screen" width="3" height="3" patternUnits="userSpaceOnUse"
             patternTransform="rotate(45)">
      <circle cx="1.5" cy="1.5" r="0.42" fill="#efede6" fill-opacity="0.15"/>
    </pattern>
  </defs>
"""
    m = re.search(r"<svg[^>]*>\s*", svg)
    if not m:
        return svg
    svg = svg[:m.end()] + defs + svg[m.end():]

    vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    if vb:
        w, h = vb.group(1), vb.group(2)
        screen = (f'  <rect x="0" y="0" width="{w}" height="{h}" '
                  f'fill="url(#press-screen)" pointer-events="none"/>\n')
        svg = svg.replace("</svg>", screen + "</svg>")
    return svg


def main() -> int:
    check = "--check" in sys.argv
    files = [f for f in sorted(SRC.glob("*.svg")) if f.name not in EXCLUDE]
    if not files:
        print(f"no SVGs found in {SRC}", file=sys.stderr)
        return 1

    changed = 0
    for f in files:
        before = f.read_text()
        after = restyle(before)
        if after != before:
            changed += 1
            if not check:
                f.write_text(after)
        state = "would restyle" if check else "restyled"
        if after != before:
            print(f"  {state}: {f.name}")

    print(f"\n{changed}/{len(files)} diagrams {'need restyling' if check else 'restyled'}")

    leftover = []
    for f in files:
        t = f.read_text()
        for bad in ("#e8a835", "#5bc0be", "#c9a050", "JetBrains"):
            if bad in t:
                leftover.append((f.name, bad))
    if leftover:
        print("\nold language still present:", file=sys.stderr)
        for n, b in leftover:
            print(f"  {n}: {b}", file=sys.stderr)
        return 1
    print("no old palette or typeface remains")

    # The figures are loaded with <img src="*.svg">, which parses them as
    # strict XML. An invalid file renders as a broken image with no error,
    # so validity is checked here rather than discovered in the browser.
    import xml.etree.ElementTree as ET
    invalid = []
    for f in files:
        try:
            ET.parse(f)
        except ET.ParseError as e:
            invalid.append((f.name, str(e)))
    if invalid:
        print("\ninvalid SVG (will not render in <img>):", file=sys.stderr)
        for n, e in invalid:
            print(f"  {n}: {e}", file=sys.stderr)
        return 1
    print(f"all {len(files)} parse as valid XML")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

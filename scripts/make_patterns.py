"""Draws the home cards' liner patterns into frontend/public/patterns/<occasion>.svg. Run: python3 /app/scripts/make_patterns.py"""
TILE = 340
HEAD = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{TILE}" height="{TILE}" viewBox="0 0 {TILE} {TILE}">'
        '<style>*{{vector-effect:non-scaling-stroke}}</style>'
        '<g fill="none" stroke="{c}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">')
END = '</g></svg>'


def g(x, y, r, s, body):
    return f'<g transform="translate({x} {y}) rotate({r}) scale({s})">{body}</g>'


ring = lambda body, n, step: "".join(body.format(a=a) for a in range(0, 360, step))
# each motif drawn about 30px across around (0,0); scaled 1.2-1.85 below, so 36-56px on the card
balloon = '<path d="M0 -16 C11 -16 13 -2 7 6 C4 10 2 12 0 12 C-2 12 -4 10 -7 6 C-13 -2 -11 -16 0 -16Z"/><path d="M-2 12 L0 15 L2 12"/><path d="M0 15 C3 20 -3 24 1 30"/>'
candle = '<rect x="-3" y="-6" width="6" height="18" rx="1"/><path d="M0 -6 V-9"/><path d="M0 -10 C-3 -13 -1 -17 0 -19 C1 -17 3 -13 0 -10Z"/>'
hat = '<path d="M-10 10 L0 -14 L10 10 Z"/><path d="M-10 10 Q0 14 10 10"/><circle cx="0" cy="-16" r="2.2"/><path d="M-5 -2 L4 2 M-7 4 L7 6"/>'
dots = '<circle cx="0" cy="0" r="1.6"/><circle cx="9" cy="5" r="1.2"/><circle cx="-6" cy="9" r="1.4"/><path d="M14 -6 l3 3"/>'
bell = ('<path d="M-9 8 C-9 -4 -6 -11 0 -11 C6 -11 9 -4 9 8 Z"/><path d="M-11 8 H11"/><circle cx="0" cy="11" r="2"/><path d="M0 -11 V-14"/>'
        '<path d="M0 -14 C-6 -20 -12 -16 -7 -13 C-4 -12 -2 -13 0 -14 C2 -13 4 -12 7 -13 C12 -16 6 -20 0 -14Z"/>')
holly = ('<path d="M0 0 C-4 -6 -10 -6 -16 -10 C-14 -6 -16 -3 -13 0 C-16 2 -15 5 -18 7 C-11 6 -6 4 0 0Z"/>'
         '<path d="M0 0 C4 -6 10 -6 16 -10 C14 -6 16 -3 13 0 C16 2 15 5 18 7 C11 6 6 4 0 0Z"/><circle cx="-2" cy="4" r="2.5"/><circle cx="3" cy="5" r="2.5"/>')
coupe = '<path d="M-11 -8 Q0 6 11 -8 Z"/><path d="M0 -1 V12"/><path d="M-6 13 H6"/>'
star = '<path d="M0 -8 L2 -2 L8 0 L2 2 L0 8 L-2 2 L-8 0 L-2 -2 Z"/>'
disco = ('<circle cx="0" cy="0" r="12"/><path d="M-12 0 H12 M0 -12 V12"/><path d="M-10 -6 Q0 -4 10 -6 M-10 6 Q0 4 10 6"/>'
         '<path d="M-5 -11 Q-7 0 -5 11 M5 -11 Q7 0 5 11"/><path d="M0 -12 V-17"/>')
key = '<circle cx="-10" cy="0" r="6"/><circle cx="-10" cy="0" r="2"/><path d="M-4 0 H14 M10 0 V5 M14 0 V4"/>'
doorbell = '<rect x="-6" y="-10" width="12" height="20" rx="3"/><circle cx="0" cy="2" r="3"/><path d="M-2 -6 H2"/>'
note = '<path d="M-4 8 V-10 L8 -13 V5"/><ellipse cx="-7" cy="8" rx="3.5" ry="2.5"/><ellipse cx="5" cy="5" rx="3.5" ry="2.5"/>'
daisy = ring('<ellipse cx="0" cy="-8" rx="3" ry="6" transform="rotate({a})"/>', 8, 45) + '<circle cx="0" cy="0" r="3"/>'
sun = '<circle cx="0" cy="0" r="6"/>' + ring('<path d="M0 -10 V-14" transform="rotate({a})"/>', 8, 45)
basket = '<path d="M-14 -2 H14 L10 12 H-10 Z"/><path d="M-9 -2 C-9 -16 9 -16 9 -2"/><path d="M-12 4 H12 M-5 -2 L-4 12 M5 -2 L4 12"/>'
gingham = '<rect x="-9" y="-9" width="18" height="18" rx="1"/><path d="M-3 -9 V9 M3 -9 V9 M-9 -3 H9 M-9 3 H9"/>'
rosette = '<circle cx="0" cy="0" r="4"/>' + ring('<path d="M0 -6 C4 -9 4 -14 0 -17 C-4 -14 -4 -9 0 -6Z" transform="rotate({a})"/>', 8, 45) + '<circle cx="0" cy="0" r="20"/>'
paisley = '<path d="M0 12 C-12 12 -14 -2 -6 -8 C0 -12 8 -14 10 -20 C14 -10 12 12 0 12Z"/><path d="M-2 6 C-7 5 -7 -1 -3 -3 C1 -5 4 -6 5 -9"/>'
marigold = ring('<path d="M0 -4 C3 -8 2 -12 0 -13 C-2 -12 -3 -8 0 -4Z" transform="rotate({a})"/>', 12, 30) + '<circle cx="0" cy="0" r="3"/>'
diya = '<path d="M-14 2 Q0 14 14 2 Z"/><path d="M8 2 L16 -1"/><path d="M0 -3 C-3 -7 -1 -12 0 -14 C1 -12 3 -7 0 -3Z"/>'
rings = '<circle cx="-5" cy="2" r="8"/><circle cx="5" cy="2" r="8"/><path d="M3 -6 L5 -10 L7 -6"/>'
rose = ('<path d="M0 0 C3 -3 0 -6 -3 -3 C-6 0 -2 5 3 3 C8 0 5 -8 -1 -8 C-8 -8 -10 2 -5 6 C0 10 9 7 9 0"/>'
        '<path d="M-2 10 C-1 14 -3 18 -2 22 M-2 15 C2 14 4 15 5 17"/>')
dove = ('<path d="M-14 2 C-8 -2 -2 2 2 0 C4 -6 9 -8 12 -6 L16 -7 L13 -4 C13 4 4 8 -4 7 C-8 7 -11 5 -14 2Z"/>'
        '<path d="M-2 2 C0 -6 -4 -12 -10 -12 C-6 -6 -6 -2 -4 2"/>')

# seven motifs per tile, well spaced; (x, y, angle, scale)
SPOTS = [(56, 60, -12, 1.55), (196, 46, 8, 1.25), (292, 150, 14, 1.45), (140, 170, -6, 1.8), (46, 262, 10, 1.3), (222, 270, -14, 1.65), (300, 318, 6, 1.2)]
P = {  # 18% darker than the card (18% lighter on the dark cards)
    "birthday": ("#C6AFAB", [balloon, dots, candle, hat, dots, balloon, candle]),
    # the seasonal card shows one season at a time: Christmas until 26 December, then New Year's Eve
    "christmas": ("#47675A", [bell, holly, bell, holly, holly, bell, holly]),
    "new_year": ("#47675A", [coupe, star, coupe, star, coupe, coupe, star]),
    "house_party": ("#A0504A", [disco, key, note, doorbell, note, disco, key]),
    "outdoor_party": ("#A6B29F", [daisy, sun, basket, gingham, sun, daisy, gingham]),
    "indian_wedding": ("#C2903D", [rosette, paisley, marigold, diya, marigold, paisley, diya]),
    "us_wedding": ("#CAC3B4", [rings, rose, dove, rings, dove, rose, rings]),
}
for k, (c, motifs) in P.items():
    body = "".join(g(x, y, r, s, m) for (x, y, r, s), m in zip(SPOTS, motifs))
    open(f"/app/frontend/public/patterns/{k}.svg", "w").write(HEAD.format(c=c) + body + END)
# US wedding: lace scallops along the card's top and bottom edges
LACE = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="12" viewBox="0 0 24 12"><g fill="none" stroke="#CAC3B4" stroke-width="1.5" stroke-linecap="round"{flip}>'
        '<path d="M0 1 q6 9 12 0 q6 9 12 0"/><circle cx="6" cy="7" r="1.1"/><circle cx="18" cy="7" r="1.1"/></g></svg>')
open("/app/frontend/public/patterns/lace.svg", "w").write(LACE.format(flip=""))
open("/app/frontend/public/patterns/lace-bottom.svg", "w").write(LACE.format(flip=' transform="matrix(1 0 0 -1 0 12)"'))
print("ok")

IMAGE_RULES = (
    "Format: tall portrait, 9:16, 1080 by 1920 pixels.\n"
    "Absolutely no words, letters, numbers, typography, logos, signatures or watermarks anywhere in the image.\n"
    "Keep the stated text area empty, calm and uncluttered.\n"
    "The artwork fills the entire frame edge to edge. Not a mockup: no card or paper photographed on a table, no white margin or border around the artwork.\n"
    "It must look printed, painted or photographed on real paper or fabric: visible grain, paper fibre, ink or brush texture. Flat, even lighting.\n"
    "Not glossy, not a 3D render, no neon glow, no lens flare, no plastic-looking skin. Prefer objects and hands to faces.\n"
    "Original artwork. Do not reproduce any existing invitation, poster or illustration."
)


def _v(display, accent, color, accent_color=None, caps=True):
    return {"display": display, "accent": accent, "color": color,
            "accent_color": accent_color or color, "caps": caps}


def _area(x, y, w, h):
    return {"x": x, "y": y, "w": w, "h": h}


HOUSE_PARTY = [
    {
        "id": "hp-megaphone-collage", "name": "Megaphone collage",
        "prompt": "Vintage cut-out collage on coral-red paper printed with coarse halftone dots. Black-and-white photo cut-outs with white sticker outlines placed only around the edges: a megaphone, a silver disco ball, two hands clinking cocktail glasses, a microphone. One yellow and one blue comic starburst shape (blank, no lettering). Text area: the centre of the page, left as plain coral halftone paper.",
        "text_areas": [_area(10, 38, 80, 24)], "align": "center", "plate": "#F3EAD7",
        "variants": [_v("Anton", "Instrument Serif", "#15130F"),
                     _v("Bebas Neue", "Playfair Display", "#15130F"),
                     _v("Archivo Black", "Cormorant Garamond", "#15130F")],
    },
    {
        "id": "hp-retro-editorial", "name": "Retro editorial",
        "prompt": "Flat 1970s magazine illustration with thick black outlines on an orange and pink ground: hands reaching for a cocktail glass, heart-shaped sunglasses, cherries, small disco balls, all placed in the top two thirds of the page. Text area: the bottom third, left as flat plain orange-pink ground with nothing in it.",
        "text_areas": [_area(8, 68, 84, 26)], "align": "left", "plate": None,
        "variants": [_v("Archivo Black", "DM Serif Display", "#15130F"),
                     _v("Anton", "Instrument Serif", "#15130F"),
                     _v("Alfa Slab One", "Playfair Display", "#15130F")],
    },
    {
        "id": "hp-scrapbook-note", "name": "Scrapbook note",
        "prompt": "Scrapbook collage on a dark purple grainy paper ground: a blank sheet of lined notebook paper taped at a slight angle in the upper part, a blank yellow sticky note in the lower right, vintage black-and-white party snapshots, paper party hats and a slice of cake around the edges. Text areas: the blank notebook paper and the blank sticky note.",
        "text_areas": [_area(16, 18, 60, 38), _area(54, 64, 32, 18)], "align": "left", "plate": None,
        "variants": [_v("Caveat", "Caveat", "#1E2A5A", caps=False),
                     _v("Kalam", "Kalam", "#1E2A5A", caps=False),
                     _v("Gochi Hand", "Gochi Hand", "#15130F", caps=False)],
    },
    {
        "id": "hp-red-line-art", "name": "Red line art",
        "prompt": "Solid deep red paper ground with a single cream hand-drawn ink line illustration of two hands clinking cocktail glasses in the centre. Two-colour screen-print look with slight ink spread and paper grain. Text areas: the plain red space above and below the drawing.",
        "text_areas": [_area(10, 6, 80, 24), _area(10, 72, 80, 20)], "align": "center", "plate": None,
        "variants": [_v("Bebas Neue", "Yellowtail", "#F4E9D2"),
                     _v("Anton", "Caveat", "#F4E9D2"),
                     _v("Oswald", "Damion", "#F4E9D2")],
    },
    {
        "id": "hp-disco-burgundy", "name": "Disco burgundy",
        "prompt": "Deep textured burgundy paper ground. Clusters of gold mirror disco balls in the top-left and bottom-left corners, small gold stars, a gold martini glass in the bottom-right corner, printed in matte gold ink. Text area: the plain burgundy centre.",
        "text_areas": [_area(16, 34, 68, 32)], "align": "center", "plate": None,
        "variants": [_v("Playfair Display", "Playfair Display", "#F3E6C8", "#D9B566", caps=False),
                     _v("Cormorant Garamond", "Cormorant Garamond", "#F3E6C8", "#D9B566", caps=False),
                     _v("Marcellus", "Instrument Serif", "#F3E6C8", "#D9B566")],
    },
    {
        "id": "hp-mint-champagne", "name": "Mint champagne",
        "prompt": "Hand-drawn art-deco illustration on mint green paper: an ornate frame, a chandelier at the top, a champagne tower and trays of coupes at the bottom, small diamond ornaments. Ink line with flat colour, like a vintage lithograph. Text area: the plain mint centre inside the frame.",
        "text_areas": [_area(22, 30, 56, 36)], "align": "center", "plate": None,
        "variants": [_v("Pinyon Script", "Marcellus", "#1F3D2B", caps=False),
                     _v("Great Vibes", "Cinzel", "#1F3D2B", caps=False),
                     _v("Pinyon Script", "Cormorant Garamond", "#1F3D2B", caps=False)],
    },
]


WALNUT_DOOR = (
    "A straight-on photograph of a tall modern interior door, closed. A flat slab door in warm walnut, with fine engraved lines "
    "inlaid in thin brass that fan out like a sunburst from the handle across the whole door. A single pill-shaped handle in "
    "brushed brass on the right side. A slim matching walnut frame. Plain warm-white wall around it, pale oak floor below. "
    "A small round brass doorbell button with a soft light ring on the wall to the right of the door, at handle height. "
    "Soft, low, warm sunlight from the right, with a gentle patch of light on the wall. Calm, minimal, expensive-looking. "
    "Tall portrait, 9 by 16. The door fills most of the frame, perfectly front-facing, with its edges vertical and parallel "
    "to the frame.\nNot wanted: aged or rustic wood, panels, carvings, knockers, wreaths, plants, furniture, numbers, letters, "
    "extra objects, illustration or cartoon style. It must look like a real photograph."
)

OPENINGS = [
] + [
    {
        "id": f"open-house-door-walnut-{n}", "name": f"Walnut sunburst door {n}", "occasion": "house_party", "photo": True,
        "prompt": WALNUT_DOOR,
        # door leaf, then the bell; the vision check replaces these with measured boxes after each generation
        "text_areas": [_area(18, 10, 64, 80), _area(86, 46, 8, 5)], "align": "center", "plate": None, "variants": [],
    } for n in (1, 2, 3)
] + [
    # the host's own red door photo, used as it is; the layers are cut from it on startup
    {"id": "open-house-door-red-1", "name": "Red door (your photo)", "occasion": "house_party", "photo": True, "uploaded": True,
     "prompt": "The host's red door photo, used as it is.", "status": "ready",
     "image_path": "knock-knock/art/open-house-door-red-1/963fcaaf40.jpg", "image_version": "963fcaaf40",
     "corners": [{"x": 17, "y": 7}, {"x": 84, "y": 7}, {"x": 84, "y": 86}, {"x": 17, "y": 86}],
     "bell": {"x": 93.5, "y": 46, "d": 6}, "hinge": "left",
     "text_areas": [_area(17, 7, 67, 79), {"x": 90.5, "y": 44, "w": 6, "h": 4}], "align": "center", "plate": None, "variants": []},
]



PEARL = (
    "An abstract surface like brushed mother-of-pearl, with long sweeping curved strokes flowing across it in fine parallel "
    "lines. Colours drift softly from warm pearl white and pale cream at the top into pale powder blue and soft periwinkle "
    "lower down, with faint touches of rainbow sheen where the light catches. Very pale overall, soft and calm, no hard edges, "
    "no objects, no letters, no words, no logos, no frame. Fill the whole image edge to edge."
)

# the maker screens' page background: each candidate is made tall for phones and wide for laptops
BACKGROUNDS = [
    {"id": f"bg-pearl-{n}", "name": f"Brushed pearl {n}", "occasion": "maker", "plain": True, "prompt": PEARL,
     "text_areas": [_area(0, 0, 100, 100)], "align": "center", "plate": None, "variants": []}
    for n in (1, 2, 3)
] + [
    # the host's own gold silk picture: tall = the picture cleaned and enlarged, wide = the same picture extended at the sides
    {"id": "bg-gold-1", "name": "Gold silk (your picture)", "occasion": "maker", "plain": True, "status": "ready",
     "prompt": "The host's uploaded gold silk picture, used as it is.",
     "text_areas": [_area(0, 0, 100, 100)], "align": "center", "plate": None, "variants": [],
     "image_path": "knock-knock/art/bg-gold-1/cc5df2b524.jpg", "image_version": "cc5df2b524",
     "wide_path": "knock-knock/art/bg-gold-1/wide-03c53c4277.jpg", "wide_version": "03c53c4277"},
]


def seed_templates():
    docs = []
    for order, t in enumerate(HOUSE_PARTY):
        docs.append({**t, "occasion": "house_party", "order": order, "kind": "template"})
    for order, t in enumerate(OPENINGS):
        docs.append({**t, "order": order, "kind": "opening"})
    for order, t in enumerate(BACKGROUNDS):
        docs.append({**t, "order": order, "kind": "background"})
    return docs

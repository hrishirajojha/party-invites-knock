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
        "id": "hp-desi-pop", "name": "Desi pop",
        "prompt": "Holographic blue-violet iridescent foil sheet with visible film grain, deep and dark in tone. Along the bottom edge only, Indian pop-art illustration in a printed screen-print style: a vinyl turntable, sunglasses, a large pink lotus, marigolds, hands with bangles. Text area: the upper middle of the page, left as plain dark foil.",
        "text_areas": [_area(10, 16, 80, 32)], "align": "center", "plate": None,
        "variants": [_v("Archivo Black", "Instrument Serif", "#FFFFFF"),
                     _v("Anton", "Playfair Display", "#FFFFFF"),
                     _v("Bebas Neue", "Cormorant Garamond", "#FFFFFF")],
    },
    {
        "id": "hp-carpet-velvet", "name": "Carpet and velvet",
        "prompt": "A wide border of patchworked vintage Persian and Indian carpets, photographed flat, framing a large centre panel of worn deep-maroon velvet. Pink lotus flowers at the top-left and bottom-right corners only. Text area: the plain velvet panel in the centre.",
        "text_areas": [_area(22, 24, 56, 52)], "align": "center", "plate": None,
        "variants": [_v("Cormorant Garamond", "Cormorant Garamond", "#F3E6C8", "#D9B566", caps=False),
                     _v("Playfair Display", "Playfair Display", "#F3E6C8", "#D9B566", caps=False),
                     _v("Marcellus", "Cormorant Garamond", "#F3E6C8", "#D9B566")],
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
        "id": "hp-sticker-party", "name": "Sticker party",
        "prompt": "Printed white paper with black polka dots, a large blank soft-pink rectangular paper panel in the centre, pastel paper bunting along the top edge, glitter star stickers, a silver disco ball sticker, cocktail glass stickers and gem stickers placed around the panel. Text area: the plain pink panel.",
        "text_areas": [_area(20, 32, 60, 36)], "align": "center", "plate": None,
        "variants": [_v("Archivo Black", "Yellowtail", "#15130F"),
                     _v("Anton", "Pacifico", "#15130F"),
                     _v("Bebas Neue", "Damion", "#15130F")],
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


OPENINGS = [
    {
        "id": "open-house-door", "name": "Front door with doorbell", "occasion": "house_party",
        "prompt": "A single closed front door photographed straight on with flat, even daylight. The door leaf fills the entire frame edge to edge, no wall or frame visible. Old wooden door with chalky deep-green paint, worn edges, visible wood grain and brush marks, two recessed panels, a brass knob on the left, and a round brass doorbell button with a worn brass back plate mounted on the right side at mid height. No house number, no letters, no signage.",
        "text_areas": [_area(78, 46, 14, 8)], "align": "center", "plate": None, "variants": [],
    },
]


def seed_templates():
    docs = []
    for order, t in enumerate(HOUSE_PARTY):
        docs.append({**t, "occasion": "house_party", "order": order, "kind": "template"})
    for order, t in enumerate(OPENINGS):
        docs.append({**t, "order": order, "kind": "opening"})
    return docs

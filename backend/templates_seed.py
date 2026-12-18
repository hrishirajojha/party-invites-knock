IMAGE_RULES = (
    "Format: tall portrait, 9:16, 1080 by 1920 pixels.\n"
    "Absolutely no words, letters, numbers, typography, logos, signatures or watermarks anywhere in the image.\n"
    "Keep the stated text area empty, calm and uncluttered.\n"
    "The artwork fills the entire frame edge to edge. Not a mockup: no card or paper photographed on a table, no white margin or border around the artwork.\n"
    "It must look printed, painted or photographed on real paper or fabric: visible grain, paper fibre, ink or brush texture. Flat, even lighting.\n"
    "Not glossy, not a 3D render, no neon glow, no lens flare, no plastic-looking skin. Prefer objects and hands to faces.\n"
    "Original artwork. Do not reproduce any existing invitation, poster or illustration."
)

from textstyle import house_variants  # noqa: E402


def _v(display, accent, color, accent_color=None, caps=True):
    return {"display": display, "accent": accent, "color": color,
            "accent_color": accent_color or color, "caps": caps}


def _area(x, y, w, h):
    return {"x": x, "y": y, "w": w, "h": h}


# shared rules for every seasonal and birthday look
RULES = ("Tall portrait 9:16. Printed, painted or photographed on real paper or fabric with visible grain; not glossy, "
         "not a 3D render, no neon glow. Few elements, placed with care, nothing extra. No words, letters, numbers, logos "
         "or watermarks. No faces (hands are fine). No religious symbols. Original artwork, not a copy of any existing "
         "invitation or poster. No paper border, torn or deckled edge, or margin: the artwork runs to all four edges. ")


def _look(id_, name, mood, color, accent, prompt, areas, align="center", plate=None, occasion="house_party", **extra):
    return {"id": id_, "name": name, "font_mood": mood, "prompt": RULES + prompt, "text_areas": areas, "align": align,
            "plate": plate, "variants": house_variants(mood, color, accent, occasion), **extra}


OUTDOOR_RULES = ("Tall portrait 9:16. Printed, painted or photographed on real paper or fabric with visible grain; not glossy, "
                 "not a 3D render. Few elements, nothing extra. No words, letters, numbers, logos or watermarks. No faces. "
                 "Original artwork. ")


def _out(id_, name, mood, color, accent, prompt, areas, align="center", plate=None):
    return {**_look(id_, name, mood, color, accent, "", areas, align, plate, "outdoor_party"), "prompt": OUTDOOR_RULES + prompt}


IW_RULES = ("Tall portrait 9:16. Painted or printed on real paper with visible grain; not glossy, not a 3D render. Rich but "
            "uncluttered. No words, letters, numbers, logos or watermarks. No people's faces. No religious symbols or deity "
            "imagery. Original artwork, not a copy of any existing invitation. No paper border or margin: the artwork runs "
            "to all four edges. The text space is plain and large enough for two names and the details. ")


def _iw(id_, name, mood, color, accent, prompt, areas, align="center", plate=None):
    return {"id": id_, "name": name, "font_mood": mood, "prompt": IW_RULES + prompt, "text_areas": areas, "align": align,
            "plate": plate, "variants": house_variants(mood, color, accent, "indian_wedding")}


INDIAN = [
    _iw("iw-maroon-durbar", "Maroon durbar", "elegant", "#F3E3BE", "#D9B25E",
        "A deep maroon ground with faint tone-on-tone floral motifs. Draped maroon and gold curtains with gold tassels at the top corners only. At the bottom, a small domed white palace beside a calm river with marigolds and pink lotus flowers along the water. Text space: the plain maroon centre.",
        [_area(16, 17, 68, 33)]),
    _iw("iw-palace-scroll", "Palace scroll", "classic", "#5A1E2A", "#B5577A",
        "On a soft pink ground, two hands at the top and bottom edges hold open a cream paper scroll that fills most of the page. Inside the scroll, a scalloped arch outline hung with small lotus garlands. Text space: the plain cream inside the arch.",
        [_area(24, 30, 52, 44)]),
    _iw("iw-lotus-garden", "Lotus garden", "storybook", "#3A2418", "#B5577A",
        "A Pichwai-inspired painting on cream textured paper: pink lotus flowers, a few white cows and a small garden pavilion, with banana leaves framing the left and right edges and the bottom. Text space: the plain cream centre.",
        [_area(22, 18, 50, 34)]),
    _iw("iw-folk-sunburst", "Folk sunburst", "bold", "#3A1E12", "#C2185B",
        "Cream sunburst rays radiating from the centre, pink lotus flowers in the four corners, and bright folk-pattern borders in green, pink and marigold along the top and bottom edges only. Text space: the plain cream centre.",
        [_area(30, 39, 40, 21)]),
    _iw("iw-theatre-stage", "Theatre stage", "retro", "#3A1414", "#8E1B1B",
        "Deep red velvet theatre curtains drawn to the sides, a gold chandelier at the top, a black-and-cream checkered floor at the bottom, and one large blank cream card standing centre stage. Text space: the blank cream card.",
        [_area(28, 45, 44, 31)], plate="#F4EBD6"),
]

US_RULES = ("Tall portrait 9:16. Printed or painted on real paper with visible grain; not a 3D render. Elegant and "
            "uncluttered. No words, letters, numbers, logos or watermarks. No people's faces. Original artwork, not a copy "
            "of any existing invitation. No paper border or margin around the whole image: the artwork runs to all four "
            "edges. The text space is plain and large enough for two names and the details. ")


def _us(id_, name, mood, color, accent, prompt, areas, plate=None):
    return {"id": id_, "name": name, "font_mood": mood, "prompt": US_RULES + prompt, "text_areas": areas, "align": "center",
            "plate": plate, "variants": house_variants(mood, color, accent, "us_wedding")}


US = [
    _us("us-oxblood-seal", "Oxblood seal", "classic", "#4A1520", "#8C6A2E",
        "A deep oxblood ground with a velvet texture filling the frame, a cream scalloped card in the centre with a thin gold inner line and a faint botanical engraving at its corners. Text space: the plain centre of the cream card.",
        [_area(22, 30, 56, 40)]),
    _us("us-stained-glass", "Stained glass", "storybook", "#4A1E28", "#7A2E3A",
        "An arched stained-glass window frame in burgundy, blush pink and sage green with dark lead lines and roses in the corners, around a blank cream parchment centre. Text space: the blank cream parchment centre.",
        [_area(24, 30, 52, 44)]),
    _us("us-golden-sun", "Golden sun", "elegant", "#3A2A14", "#9C7A2E",
        "A warm ivory and gold background filling the whole frame, with embossed gold foil sun, moon and star motifs around the edges, and a torn-edge aged parchment sheet in the centre. No navy, no dark sky and no night colours anywhere. Text space: the plain parchment sheet.",
        [_area(22, 28, 56, 44)]),
    _us("us-rococo-romance", "Rococo romance", "elegant", "#4A2A30", "#B5577A",
        "A painted pastel rococo frame with pink roses and gold scrollwork around the edges, and two white swans at the top whose necks form a heart. Text space: the soft cream centre.",
        [_area(22, 32, 56, 36)]),
    _us("us-coastal-navy", "Coastal navy", "classic", "#1E2A4A", "#2E4A7A",
        "Indigo watercolour waves, starfish and shells around the edges, and a cream textured card in the centre with a thin navy double line. Text space: the plain centre of the cream card.",
        [_area(24, 30, 52, 40)]),
    _us("us-night-sky", "Night sky", "elegant", "#1E1E3A", "#3A3A7A",
        "A deep indigo starry sky with gold starbursts and an engraved moon in the top-left corner, and in the centre a sheet of cream paper with torn edges. Text space: the plain cream paper centre.",
        [_area(27, 34, 50, 38)]),
    _us("us-lace-lilies", "Lace and lilies", "classic", "#3A3228", "#8C7A5A",
        "A cream lace border on warm ivory paper, with white lilies at the top-left and bottom-right corners only. Text space: the blank ivory centre.",
        [_area(20, 28, 56, 38)]),
]

OUTDOOR = [
    _out("op-poolside-ticket", "Poolside ticket", "retro", "#1B2A33", "#1F6E8C",
         "Top-down photograph of swimming pool water with light ripples over a blue tile grid, nothing else. Over the water lies one large blank cream paper ticket with a perforated edge, plain, large enough for a big party name, a tagline and three lines of details.",
         [_area(18, 40, 64, 24)], plate="#F4EAD2"),
    _out("op-garden-table", "Garden table", "storybook", "#2B3A26", "#5E7F3A",
         "Loose watercolour on cream speckled paper. The bottom half only: a garden table set with plates and glasses, green wooden chairs, flowers on the left and right. Text space: the empty upper half of the paper.",
         [_area(10, 8, 80, 30)]),
    _out("op-vineyard-lunch", "Vineyard lunch", "elegant", "#2E2A1E", "#6B4A7A",
         "Watercolour on cream textured paper: a grapevine garland across the top edge only, and a long wooden table set for lunch in a meadow along the bottom. Text space: the empty middle of the paper.",
         [_area(10, 26, 80, 36)]),
    _out("op-dusk-garden", "Dusk garden", "classic", "#2A1E22", "#7A2E3A",
         "Indian miniature painting style on handmade paper: a garden at dusk with a soft pink sky, dense dark-green trees on the left and right, two deer, a lotus pond in front at the bottom. Text space: the calm pink sky and plain lawn in the centre.",
         [_area(22, 5, 56, 27)]),
    _out("op-brunch-plate", "Brunch plate", "retro", "#1E2A52", "#B3261E",
         "Watercolour seen from directly above: a yellow and white striped tablecloth, a large empty blue scalloped plate in the centre, a lemon drink, a croissant and cherries around it near the edges. Text space: on the plate.",
         [_area(24, 36, 52, 30)], plate="#FFF6E3"),
    _out("op-red-marker-note", "Red marker note", "handmade", "#B3261E", "#15130F",
         "Photograph of a sheet of crumpled white paper with red marker doodles of a bottle and a cocktail glass only around the edges, and a red marker pen resting on the paper at the bottom. Text space: the plain centre of the paper.",
         [_area(20, 26, 58, 40)]),
]


NEW_YEAR = [
    _look("ny-midnight-sparklers", "Midnight sparklers", "elegant", "#F6EBCF", "#E2C06A",
          "Deep navy night sky with fine film grain. Two hands hold lit sparklers at the lower left and lower right corners, a few gold sparks drifting upward. Text space: the dark, plain centre of the sky, large enough for a big party name, a tagline and three lines of details, for light text.",
          [_area(12, 16, 76, 36)]),
    _look("ny-champagne-tower", "Champagne tower", "classic", "#1B1712", "#8A6A2A",
          "Warm ivory paper with ink and wash illustration: a tower of champagne coupes along the bottom third, small gold confetti dots near the top edge only. Text space: the plain upper half of the page, empty ivory paper, large enough for a big party name, a tagline and three lines of details.",
          [_area(10, 10, 80, 40)]),
    _look("ny-disco-countdown", "Disco countdown", "bold", "#15130F", "#15130F",
          "Matte black ground with paper grain. A large silver mirror ball cropped by the top edge, soft flecks of reflected light on the black. A torn gold paper band runs straight across the middle of the page, plain, for the party name. Below it a calm, plain dark area for the details.",
          [_area(6, 47, 88, 11), _area(12, 64, 76, 24)]),
    _look("ny-confetti-morning", "Confetti morning", "retro", "#15130F", "#B3261E",
          "Cream paper with real paper confetti and curled streamers in red, cobalt and pink, scattered only around the edges. Text space: one plain ivory card lying flat in the centre, large enough for a big party name, a tagline and three lines of details.",
          [_area(20, 28, 60, 48)], plate="#FBF6EA"),
    _look("ny-midnight-watch", "Midnight watch", "elegant", "#F3E6C8", "#D9B66A",
          "Photograph with film grain: deep black velvet fabric with soft nap fills the frame. An antique gold pocket watch with its chain lies in the lower right corner only, its plain face with no numerals or markings and two hands: the long minute hand points to the upper LEFT, toward the 11 o'clock position (about 30 degrees left of straight up), and the short hour hand points almost straight up, tilted a hair to the left: the time is 11:55, five minutes to midnight. Both hands lean left of vertical. Text space: the plain dark velvet of the upper two thirds, for light text, plain and large enough for a big name, a tagline and three lines of details. Never a painted box or blank rectangle: the text space is part of the picture itself.",
          [_area(10, 8, 80, 50)]),
    _look("ny-gold-fringe", "Gold fringe", "bold", "#F3E6C8", "#D9B66A",
          "Photograph with film grain: a gold foil fringe curtain fills the whole frame, matte, softly catching light, no glow. In front of it, hanging from a thin black thread at the top centre, one large matte black paper card with visible paper fibre, about two thirds of the image width and two fifths of its height. Text space: the black paper card, for light text, plain and large enough for a big name, a tagline and three lines of details. Never a painted box or blank rectangle: the text space is part of the picture itself.",
          [_area(21, 31, 58, 30)]),
]
CHRISTMAS = [
    _look("xm-red-velvet-bow", "Red velvet bow", "elegant", "#F7EBD8", "#E8CFA0",
          "Deep red velvet-textured fabric ground with soft nap. One large satin bow in the same deep red at the top centre. Text space: the plain velvet centre, large enough for a big party name, a tagline and three lines of details.",
          [_area(14, 38, 72, 36)]),
    _look("xm-pine-and-paper", "Pine and paper", "storybook", "#2A1A0E", "#5A3A1E",
          "Cream paper photographed from above: fresh pine branches and dried orange slices framing the edges only. In the centre one large blank brown kraft paper gift tag with a string. Text space: the brown paper gift tag.",
          [_area(30, 38, 40, 36)], plate="#C9A27A"),
    *[_look(f"xm-pine-tag-{n}", f"Pine and big tag {n}", "storybook", "#2A1A0E", "#5A3A1E",
            "Cream paper photographed from above, filling the whole frame edge to edge: fresh pine branches and dried orange "
            "slices only in a thin band around the outer edges. Hanging from a short twine string at the top centre, one huge "
            "blank brown kraft paper gift tag that dominates the picture: the tag is 70 percent of the image width (its left "
            "and right sides reach close to the pine at the edges) and half of the image height, its centre a little below "
            "the middle. The tag is plain, empty and flat. Text space: the brown paper gift tag.",
            [_area(23, 38, 55, 32) if n == 1 else _area(21, 32, 59, 44)], plate="#C9A27A") for n in (1, 2)],
    _look("xm-snowy-window", "Snowy window", "storybook", "#F3EEE2", "#F0C987",
          "Night blue, painted gouache with paper grain. A frosted window glowing with warm yellow light in the upper half, soft snow falling. The lower third is plain dark night blue. Text space: the dark lower third, large enough for a big party name, a tagline and three lines of details.",
          [_area(10, 66, 80, 26)]),
    _look("xm-retro-ornaments", "Retro ornaments", "retro", "#1D2B24", "#B3261E",
          "1960s screen-print style on mint green paper: illustrated baubles hanging on strings from the top edge, filling only the top third. Text space: the plain mint lower two thirds, large enough for a big party name, a tagline and three lines of details.",
          [_area(10, 40, 80, 50)]),
    _look("xm-tartan-place-card", "Tartan place card", "classic", "#2A1A0E", "#7A1E1E",
          "Photograph from directly above: red and green wool tartan fabric with visible weave fills the frame. In the centre lies one large plain cream paper place card, about two thirds of the image width, tied with natural twine, with one small sprig of holly with red berries tucked under the twine at its top corner. Text space: the plain cream place card, plain and large enough for a big name, a tagline and three lines of details. Never a painted box or blank rectangle: the text space is part of the picture itself.",
          [_area(34, 34, 52, 44)]),
    _look("xm-stitched-wreath", "Stitched wreath", "storybook", "#2A2A1E", "#8A1E1E",
          "Photograph from directly above: natural linen fabric with visible weave fills the frame, stretched in a large wooden embroidery hoop whose wood touches near the left and right edges. On the linen, a cross-stitch embroidered round wreath of green leaves and red berries in small stitches. The linen inside the wreath is plain and empty. Text space: the plain linen inside the wreath, plain and large enough for a big name, a tagline and three lines of details. Never a painted box or blank rectangle: the text space is part of the picture itself.",
          [_area(28, 37, 44, 26)]),
]
BIRTHDAY = [
    _look("bd-candle-glow", "Candle glow", "elegant", "#F7EDDC", "#F0C987",
          "Film photograph with grain on a dark ground: a close view of lit birthday candles along the bottom third, soft blurred warm light behind them. Text space: the plain dark upper centre, large enough for a big party name, a tagline and three lines of details.",
          [_area(12, 12, 76, 40)]),
    _look("bd-balloon-bunch", "Balloon bunch", "handmade", "#1E1A16", "#B3261E",
          "Cream watercolour paper with painted balloons clustered at the top right, their strings trailing down the right side. Text space: the plain lower left and centre, large enough for a big party name, a tagline and three lines of details.",
          [_area(8, 40, 62, 48)], align="left"),
    _look("bd-party-hat-collage", "Party hat collage", "bold", "#15130F", "#1F3FA8",
          "Cut-out paper collage on cobalt blue paper: party hats, a slice of cake and paper streamers, each with a white sticker outline, placed only around the edges. Text space: a plain cream paper panel in the centre.",
          [_area(22, 28, 56, 52)], plate="#F4EBD6"),
    _look("bd-kids-pop", "Confetti pop", "bold", "#15130F", "#B3261E",
          "Bold, bright screen-print on thick cream paper for a kid's party: big flat shapes in tomato red, sunny yellow, cobalt and grass green; chunky balloons, a cake with three candles and paper stars, placed only along the top and bottom edges. Text space: a plain cream band across the middle, large enough for a big name, a tagline and three lines of details.",
          [_area(10, 34, 80, 34)]),
    _look("bd-evening-glam", "Midnight glam", "elegant", "#F3E6C8", "#D9B66A",
          "Dark and glamorous evening photograph with film grain: a near-black velvet ground, a tall crystal coupe and a few loose gold ribbons curling in from the lower right corner, a faint warm glow. Text space: the plain dark upper two thirds, large enough for a big name, a tagline and three lines of details, for light text.",
          [_area(10, 10, 80, 46)]),
    _look("bd-soft-pastel", "Pastel frosting", "storybook", "#3A2A33", "#B5577A",
          "Soft pastel watercolour on cotton paper: pale pink, butter yellow and powder blue swirls of frosting and a few sugar sprinkles only around the edges, lots of soft air. Text space: the plain pale centre, large enough for a big name, a tagline and three lines of details.",
          [_area(16, 28, 68, 42)]),
    _look("bd-cake-top", "Cake top", "storybook", "#4A2232", "#B5577A",
          "Photograph from directly above: a round pastel pink frosted cake fills the frame almost to the edges, with ornate piped frosting borders around its rim and glossy red cherries placed evenly around the edge. The centre of the cake top is smooth, plain pink frosting. Text space: the smooth frosting in the centre, plain and large enough for a big name, a tagline and three lines of details. Never a painted box or blank rectangle: the text space is part of the picture itself.",
          [_area(16, 30, 68, 40)], occasion="birthday"),
    _look("bd-instant-photo", "Instant photo", "handmade", "#2A2118", "#B3261E",
          "Close-up photograph, the camera so close that a butter-yellow painted wall with visible brush texture fills the entire frame to all four edges: no unpainted paper, no cream or white edge, no margin anywhere. Across the top, a string of small round paper lanterns. In the centre, one large blank cream instant photo, about two thirds of the image width, taped to the wall with strips of patterned washi tape at its top corners; its picture area is blank cream, nothing printed. Text space: the blank picture area of the photo, plain and large enough for a big name, a tagline and three lines of details. Never a painted box or blank rectangle: the text space is part of the picture itself.",
          [_area(24, 34, 53, 30)], occasion="birthday"),
    _look("bd-sprinkle-sheet", "Sprinkle sheet", "retro", "#2A2118", "#B3261E",
          "Cream watercolour paper with visible grain. Hand-painted rainbow sprinkles, little rods in pink, yellow, blue, green and red, scattered only along the top edge and the bottom edge. The whole middle band of the page is plain cream paper. Text space: the plain cream middle band, plain and large enough for a big name, a tagline and three lines of details. Never a painted box or blank rectangle: the text space is part of the picture itself.",
          [_area(10, 22, 80, 54)], occasion="birthday"),
]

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
    for order, t in enumerate(US):
        docs.append({**t, "occasion": "us_wedding", "order": order, "kind": "template"})
    for order, t in enumerate(INDIAN):
        docs.append({**t, "occasion": "indian_wedding", "order": order, "kind": "template"})
    for order, t in enumerate(OUTDOOR):
        docs.append({**t, "occasion": "outdoor_party", "order": order, "kind": "template"})
    for order, t in enumerate(BIRTHDAY):
        docs.append({**t, "occasion": "birthday", "order": order, "kind": "template"})
    for group, looks in (("christmas", CHRISTMAS), ("new_year", NEW_YEAR)):
        for order, t in enumerate(looks):
            docs.append({**t, "occasion": "seasonal_party", "group": group, "order": order, "kind": "template"})
    for order, t in enumerate(OPENINGS):
        docs.append({**t, "order": order, "kind": "opening"})
    for order, t in enumerate(BACKGROUNDS):
        docs.append({**t, "order": order, "kind": "background"})
    return docs

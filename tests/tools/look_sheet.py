"""Contact sheet of looks, grouped by kind, text spaces outlined.
Run: cd /app/backend && set -a && . ./.env && set +a && python3 /app/tests/tools/look_sheet.py <out.jpg> <title> <group=id,id,...> ...
"""
import io, os, sys
import pymongo
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, "/app/backend")
from storage import get_object

db = pymongo.MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
out, title, groups = sys.argv[1], sys.argv[2], [g.split("=", 1) for g in sys.argv[3:]]
S = float(os.environ.get("SHEET_SCALE", "1"))
TW, TH, PAD, HEAD = int(270 * S), int(480 * S), 24, 64
F = lambda s: ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", s)
cols = max(len(ids.split(",")) for _, ids in groups)
W = PAD + cols * (TW + PAD)
H = 90 + len(groups) * (HEAD + TH + 40 + PAD)
sheet = Image.new("RGB", (W, H), "#EDE6DA"); d = ImageDraw.Draw(sheet)
d.text((PAD, 28), title, fill="#15130F", font=F(30))
y = 90
for name, ids in groups:
    ids = ids.split(",")
    d.text((PAD, y + 18), f"{name} · {len(ids)}", fill="#15130F", font=F(26)); y += HEAD
    for i, tid in enumerate(ids):
        t = db.templates.find_one({"id": tid})
        r = get_object(t["image_path"]); data = r[0] if isinstance(r, tuple) else r
        im = Image.open(io.BytesIO(data)).convert("RGB").resize((TW, TH))
        dd = ImageDraw.Draw(im)
        for a in t["text_areas"]:
            x0, y0 = a["x"] / 100 * TW, a["y"] / 100 * TH
            dd.rectangle([x0, y0, x0 + a["w"] / 100 * TW, y0 + a["h"] / 100 * TH], outline="#00E0FF", width=2)
        x = PAD + i * (TW + PAD)
        sheet.paste(im, (x, y))
        d.text((x, y + TH + 8), t["name"], fill="#15130F", font=F(18))
    y += TH + 40 + PAD
sheet.save(out, quality=82)
print("saved", out, sheet.size)

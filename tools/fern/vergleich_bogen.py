# Kontrollbild Fernsicht Fassung 2: vorher (Prüfung A2, Stand 2174fd3) | nachher (Fassung 2), je Zeile ein Blick.
# Mac mini: ~/drift/venv/bin/python -I vergleich_bogen.py <vorher-ordner> <nachher-ordner> <aus.jpg> name1,name2,... (oder vorher:nachher)
import sys, os
from PIL import Image, ImageDraw, ImageFont
vor, nach, aus, namen = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(',')
B, H = 640, 360; zeilen = []
try: font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 18)
except Exception: font = ImageFont.load_default()
for n in namen:
    nv_, nn_ = (n.split(':') + [n])[:2] if ':' in n else (n, n)      # 'vorher:nachher', falls die Namen abweichen
    a = next((os.path.join(vor, f) for f in sorted(os.listdir(vor)) if f.startswith(nv_)), None)
    b = next((os.path.join(nach, f) for f in sorted(os.listdir(nach)) if f.startswith(nn_)), None)
    n = nn_
    z = Image.new('RGB', (2 * B + 6, H), (255, 255, 255))
    for i, p in enumerate((a, b)):
        if p: z.paste(Image.open(p).convert('RGB').resize((B, H), Image.LANCZOS), (i * (B + 6), 0))
    d = ImageDraw.Draw(z)
    for i, t in enumerate(('vorher ' + n, 'Fassung 2 ' + n)):
        d.rectangle([i * (B + 6), 0, i * (B + 6) + 12 + d.textlength(t, font=font), 26], fill=(0, 0, 0)); d.text((i * (B + 6) + 6, 3), t, fill=(255, 255, 255), font=font)
    zeilen.append(z)
bild = Image.new('RGB', (2 * B + 6, len(zeilen) * (H + 6) - 6), (255, 255, 255))
for i, z in enumerate(zeilen): bild.paste(z, (0, i * (H + 6)))
q = 80
while True:
    bild.save(aus, quality=q, optimize=True)
    if os.path.getsize(aus) <= 300 * 1024 or q <= 40: break
    q -= 8
print(aus, os.path.getsize(aus) >> 10, 'KB', bild.size)

import sys, os, wave, subprocess, textwrap
import numpy as np
import pyopenjtalk
from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
BG = (251, 246, 239)
BLUE = (30, 136, 200); ORG = (239, 125, 26); GRN = (42, 157, 92); RED = (217, 83, 79); INK = (34, 34, 34)
FONT = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
def F(sz): return ImageFont.truetype(FONT, sz)
OUT = sys.argv[1]
ASSETS = "/tmp/gen/assets"
os.makedirs(OUT, exist_ok=True)

def bold(d, xy, text, font, fill, w=1):
    d.text(xy, text, font=font, fill=fill, stroke_width=w, stroke_fill=fill)

def wrap(d, text, font, maxw):
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur); cur = ""; continue
        if ch in "、。！？」）』" and cur:
            cur += ch; continue
        if d.textlength(cur + ch, font=font) > maxw:
            # avoid line starting with punctuation
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    return lines

def base(label, color, progress=None):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 96], fill=color)
    bold(d, (28, 22), label, F(44), (255, 255, 255), 1)
    d.text((W - 28, 1250), "かたのこどもフェスタ 企業訪問ガイド（飲食ブース）", font=F(20), fill=(120, 120, 120), anchor="rs")
    return im, d

def crop_illus(name, y0, y1, width=560):
    im = Image.open(f"{ASSETS}/{name}").convert("RGB").crop((0, y0, W, y1))
    r = width / W
    return im.resize((width, int((y1 - y0) * r)))

def slide_illus(label, color, head, body, illus):
    im, d = base(label, color)
    ill = crop_illus(*illus)
    im.paste(ill, ((W - ill.width) // 2, 120))
    y = 120 + ill.height + 24
    for ln in wrap(d, head, F(52), 640):
        bold(d, (40, y), ln, F(52), INK, 1); y += 70
    y += 8
    for ln in wrap(d, body, F(38), 640):
        d.text((40, y), ln, font=F(38), fill=(60, 60, 60)); y += 56
    return im

def slide_point(label, color, num, head, body, extra=None):
    im, d = base(label, color)
    d.ellipse([40, 150, 170, 280], fill=color)
    d.text((105, 215), str(num), font=F(84), fill=(255, 255, 255), anchor="mm")
    y = 320
    for ln in wrap(d, head, F(52), 660):
        bold(d, (40, y), ln, F(52), INK, 1); y += 72
    y += 20
    d.rounded_rectangle([30, y, W - 30, y + 20 + 0], radius=0, fill=BG)
    for ln in wrap(d, body, F(46), 650):
        d.text((40, y), ln, font=F(46), fill=(60, 60, 60)); y += 68
    if extra:
        y += 30
        d.rounded_rectangle([30, y, W - 30, y + 40 + 52 * len(wrap(d, extra, F(34), 600))], radius=18, fill=(255, 244, 229), outline=ORG, width=4)
        yy = y + 20
        for ln in wrap(d, extra, F(34), 600):
            bold(d, (50, yy), ln, F(34), INK, 1); yy += 52
    return im

def bubble(d, y, who, text, active):
    isme = who == "me"
    col = BLUE if isme else ORG
    fade = (1.0 if active else 0.45)
    def mix(c): return tuple(int(255 - (255 - v) * fade) for v in c)
    font = F(43)
    lines = wrap(d, text, font, 580)
    h = 32 + 62 * len(lines)
    x0 = 24 if isme else W - 24 - 630
    # name chip
    name = "PTA会長" if isme else "お店の方"
    d.text((x0 + 8, y), name, font=F(28), fill=mix(col))
    y += 38
    d.rounded_rectangle([x0, y, x0 + 630, y + h], radius=22, fill=mix(col) if active else (255, 255, 255), outline=mix(col), width=4)
    tc = (255, 255, 255) if active else (90, 90, 90)
    if not active:
        tc = (120, 120, 120)
    yy = y + 16
    for ln in lines:
        d.text((x0 + 24, yy), ln, font=font, fill=tc); yy += 62
    return y + h + 22

def slide_dialog(label, color, lines_upto, sub=None):
    im, d = base(label, color)
    y = 130
    if sub:
        for ln in wrap(d, sub, F(30), 650):
            bold(d, (40, y), ln, F(30), (90, 90, 90), 0); y += 42
        y += 10
    for i, (who, text) in enumerate(lines_upto):
        y = bubble(d, y, who, text, i == len(lines_upto) - 1)
    return im

# ---------- TTS ----------
def tts(text, who="me"):
    if who == "me":
        x, sr = pyopenjtalk.tts(text, speed=1.0, half_tone=0.0)
    else:
        x, sr = pyopenjtalk.tts(text, speed=0.98, half_tone=-5.0)
    x = np.clip(x, -32768, 32767).astype(np.int16)
    return x, sr

def build(name, scenes):
    """scenes: list of dict(image=PIL, say=str, who=str)"""
    seg_files = []
    for i, sc in enumerate(scenes):
        x, sr = tts(sc["say"], sc.get("who", "me"))
        pad = np.zeros(int(sr * 0.7), dtype=np.int16)
        x = np.concatenate([x, pad])
        wav = f"{OUT}/tmp_{name}_{i}.wav"
        with wave.open(wav, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())
        png = f"{OUT}/tmp_{name}_{i}.png"; sc["image"].save(png)
        seg = f"{OUT}/tmp_{name}_{i}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "10", "-i", png, "-i", wav,
                        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-crf", "30", "-c:a", "aac", "-ar", "24000", "-b:a", "48k",
                        "-shortest", seg], check=True)
        seg_files.append(seg)
    lst = f"{OUT}/tmp_{name}.txt"
    open(lst, "w").write("".join(f"file '{s}'\n" for s in seg_files))
    final = f"{OUT}/{name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", final], check=True)
    # poster
    scenes[0]["image"].convert("RGB").save(f"{OUT}/{name}_poster.jpg", quality=80)
    return final


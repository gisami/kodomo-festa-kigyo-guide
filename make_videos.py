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
    d.text((W - 28, 1250), "かたのこどもフェスタ 企業訪問ガイド", font=F(20), fill=(120, 120, 120), anchor="rs")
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
    name = "PTA会長" if isme else "企業の方"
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

# ================= Video A: 心得 =================
A = []
ill_a1 = ("s32.jpg", 480, 1140)
A.append(dict(image=slide_illus("心得動画（電話の前・訪問の前に）", BLUE, "企業訪問の心得", "アポ取りの電話の前、訪問の前に、3分だけ見てください。", ("s102.jpg", 110, 980)),
              say="企業訪問の心得です。アポ取りの電話の前、訪問の前に、三分だけ見てください。"))
A.append(dict(image=slide_illus("今回の目的", ORG, "「お願い」ではなく「お誘い」", "子どもたち（小学生・中学生）のために「やりたい！」と言ってくれる企業を見つけること。同じ想いの仲間を探しましょう。", ill_a1),
              say="今回の目的は、お願いして、やってもらうことではありません。小学生、中学生の子どもたちのために、やりたい、と言ってくれる企業を見つけることです。同じ想いの仲間を、探しましょう。"))
A.append(dict(image=slide_point("心得", BLUE, 1, "最初に伝えるのは「想い」", "金額や条件の前に、まず想いを。\n「子どもたちが、地域の仕事に出会って、将来を考えるきっかけをつくりたい」\n自分の言葉で伝えてください。"),
              say="一つ目。最初に伝えるのは、条件や金額ではなく、想いです。子どもたちが、地域の仕事に出会って、将来を考えるきっかけをつくりたい。その気持ちを、自分の言葉で伝えてください。"))
A.append(dict(image=slide_point("心得", BLUE, 2, "企画案は、今はなくてOK", "PTAがバックアップしながら、子どもたちと一緒に考えます。\nまずは、仕事の紹介と、受け入れられる人数・日程を教えてください。"),
              say="二つ目。企画案は、今はなくても大丈夫です。私たちPTAがバックアップしながら、子どもたちと一緒に考えます。まずは、仕事の紹介と、受け入れられる人数や日程を、教えてください。"))
A.append(dict(image=slide_point("心得", BLUE, 3, "短く、無理をしない", "お願いするのは「10分ほど」。長居はしない。\n決まっていないことは「検討中です」と正直に。\n来場者数は見込み（未確定）です。"),
              say="三つ目。お願いするのは、じゅっぷんほど。訪問も、長居はしません。相手の都合が、一番です。決まっていないことは、検討中です、と正直に伝えましょう。"))
A.append(dict(image=slide_point("心得", GRN, 4, "断られても大丈夫", "話を聞いてもらえただけで、フェスタを知ってもらえました。\nブースが難しそうなら、協賛・景品のお願いをそっと案内。", "感謝を伝えて、笑顔で終わろう"),
              say="四つ目。断られても、大丈夫です。話を聞いてもらえただけで、フェスタを知ってもらえました。ブースが難しそうなら、協賛や景品のお願いを、そっと案内してください。"))
A.append(dict(image=slide_illus("まとめ", ORG, "売上より笑顔。信じて見守る。", "こども×企業ブースの申込締切は 12月25日（金）。さあ、声をかけてみましょう！", ("s92.jpg", 380, 1190)),
              say="売上より笑顔。信じて見守る。こども×企業ブースの申込締切は、十二月二十五日です。さあ、声をかけてみましょう。"))
build("shinnoe", A)

# ================= Video B: 伝え方イメージ =================
def dialog_scenes(label, color, sub, lines):
    sc = []
    for i, (who, show, say) in enumerate(lines):
        upto = [(w, s) for (w, s, _) in lines[: i + 1]]
        sc.append(dict(image=slide_dialog(label, color, upto, sub), say=say, who=who))
    return sc

B = []
B.append(dict(image=slide_illus("伝え方のイメージ動画", BLUE, "伝え方のイメージ", "電話 → 訪問 → 迷われたとき → お断りのとき。やり取りの例を見てみましょう。", ("s52.jpg", 360, 1060)),
              say="伝え方のイメージです。電話から、訪問、迷われたとき、お断りのときまで、やり取りの例を見てみましょう。ご自分の言葉に、言いかえて大丈夫です。"))
B += dialog_scenes("① アポ取りの電話", BLUE, None, [
    ("me", "お忙しいところ失礼します。交野市の○○小学校PTA会長の○○です。3月22日に、子どもたちが主役のおまつり「かたのこどもフェスタ」を開きます。地域のお仕事を子どもたちに紹介して、一緒にブースをつくってくださる企業さまを探しています。10分ほど、お話しにうかがってもよろしいでしょうか。",
     "お忙しいところ失礼します。交野市の、PTA会長です。三月二十二日に、子どもたちが主役のおまつり、かたのこどもフェスタを開きます。地域のお仕事を、子どもたちに紹介して、一緒にブースをつくってくださる企業さまを、探しています。じゅっぷんほど、お話しにうかがっても、よろしいでしょうか。"),
    ("co", "10分なら大丈夫ですよ。どうぞ。", "じゅっぷんなら、大丈夫ですよ。どうぞ。"),
])
B += dialog_scenes("② 訪問：まず「想い」", BLUE, None, [
    ("me", "子どもたちが、地域の仕事に出会って、将来を考えるきっかけをつくりたい。そんな思いで、このおまつりを企画しました。",
     "子どもたちが、地域の仕事に出会って、将来を考えるきっかけをつくりたい。そんな思いで、このおまつりを、企画しました。"),
    ("me", "お願いしたいのは、仕事の紹介と、子どもたちと一緒にブースを考えること。企画案は、今はなくて大丈夫。私たちがバックアップします。当日は子どもが主役で、大人はそっと見守ります。",
     "お願いしたいのは、仕事の紹介と、子どもたちと一緒に、ブースを考えることです。企画案は、今はなくて大丈夫です。私たちが、バックアップします。当日は、子どもが主役で、大人は、そっと見守ります。"),
    ("co", "それなら、うちでもできそうだね。", "それなら、うちでも、できそうだね。"),
])
B += dialog_scenes("③ 共感・やってみたい！", GRN, None, [
    ("me", "ありがとうございます！この用紙に、わかる範囲で書いてください。申込は12月25日までです。",
     "ありがとうございます！この用紙に、わかる範囲で、書いてください。申込は、十二月二十五日までです。"),
])
B += dialog_scenes("④ 迷っているとき", ORG, None, [
    ("co", "うーん、少し考えさせてもらえるかな。", "うーん、少し、考えさせてもらえるかな。"),
    ("me", "もちろんです。チラシを置いていきますね。数日後に、また一言ご連絡してもいいですか？",
     "もちろんです。チラシを、置いていきますね。数日後に、また一言、ご連絡してもいいですか？"),
])
B += dialog_scenes("⑤ ブースは難しいとき → 協賛へ", RED, None, [
    ("co", "ブースは、人手がなくて難しいな。", "ブースは、人手がなくて、難しいな。"),
    ("me", "そうですか。お話を聞いてくださって、ありがとうございます。もしよければ、協賛という応援のかたちもあります。",
     "そうですか。お話を聞いてくださって、ありがとうございます。もしよければ、協賛という、応援のかたちもあります。"),
    ("me", "1万円からで、社名を本部テント前などに掲示します。景品だけでも大歓迎で、受け取りは私たちがうかがいます。締切は2月20日です。",
     "一万円からで、社名を、本部テント前などに掲示します。景品だけでも大歓迎で、受け取りは、私たちがうかがいます。締切は、二月二十日です。"),
    ("co", "それなら、検討してみるよ。", "それなら、検討してみるよ。"),
])
B.append(dict(image=slide_illus("どの場合も", ORG, "最後は、必ず感謝を。", "断られても大丈夫。話を聞いてくれたことに「ありがとうございました」。無理に押さず、笑顔で。", ("s24.jpg", 450, 1175)),
              say="どの場合も、最後は、必ず感謝を伝えましょう。断られても、大丈夫です。無理に押さず、笑顔で。ありがとうございました。"))
build("tsutaekata", B)

for f in os.listdir(OUT):
    if f.startswith("tmp_"): os.remove(f"{OUT}/{f}")
print(os.listdir(OUT))

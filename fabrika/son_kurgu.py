"""Dünya önizlemesi için son MP4 denetimi. Yayın kuyruğuna erişmez."""
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from . import kalite_kontrol as qc


def sheet(path, dest, scenes):
    info = qc.probe(path)
    if not info["has_audio"] or info["duration"] < 5:
        raise RuntimeError("Ses veya süre denetimi başarısız")
    image = Image.new("RGB", (3*306, len(scenes)*565))
    d = ImageDraw.Draw(image)
    points = []
    start = 0
    for scene in scenes:
        dur = scene["dur"]
        points.extend([start+0.14, start+dur*.50, start+dur-.14])
        start += dur
    for n, sec in enumerate(points):
        buf = subprocess.check_output([qc._ffmpeg_exe(), "-loglevel", "error",
            "-ss", str(sec), "-i", path, "-frames:v", "1", "-vf", "scale=306:544",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        image.paste(Image.frombytes("RGB", (306, 544), buf), ((n%3)*306, (n//3)*565))
        d.text(((n%3)*306+8,(n//3)*565+544),f"{n//3+1}  |  {sec:.2f} s",font=ImageFont.truetype("DejaVuSans-Bold.ttf",15))
    image.save(dest, quality=94)


def evaluate(clip, idea):
    from . import ideas
    dest = str(Path("_son_kurgu.jpg").resolve())
    sheet(clip, dest, idea["spec"]["scenes"])
    script = [sc.get("say", "") for sc in idea["spec"]["scenes"]]
    prompt = f"""Dosyayı Read ile aç: {dest}. Son MP4'ten zaman sırasıyla 21 zaman damgalı kare. Her satır bir sahnenin başı, ortası ve sonu. Anlatım dizisinde aynı sıra kullanıldı. Anlatım: {json.dumps(script,ensure_ascii=False)}
Türkçe bilim videosunu bağımsız bir editör olarak değerlendir. Kareleri açamıyorsan hata döndür.
Ayrı ayrı 0-10 tam sayı ver: kanca, görüntü-anlatım uyumu, yazıların okunurluğu,
bilimsel açıklık ve görsel süreklilik. 5 sıradan, 8 iyi, 10 kusursuz. Ses duymadığın için ses yorumu yapma.
Sadece JSON döndür {{"puanlar":[0,0,0,0,0],"gerekce":"kare numarasıyla en önemli eksik","duzelt":"somut öneri"}}"""
    data = ideas._json(ideas._ask(prompt, image=dest))
    scores = data["puanlar"]
    if len(scores) != 5 or not all(type(x) is int and 0 <= x <= 10 for x in scores):
        raise ValueError("Puan verisi hatalı")
    score = sum(scores)/5
    passed = (idea.get("kalite") or {}).get("gecti") is True
    print("Son MP4:", scores, score, "teknik", passed, str(data["gerekce"])[:350])
    return score, passed and score >= 9 and min(scores) >= 8, data

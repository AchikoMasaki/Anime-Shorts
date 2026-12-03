"""Günlük anime anlatım videosu üretici (TR). Kullanım: python pipeline.py [adet=2]"""
import asyncio, json, os, re, subprocess, sys, time, urllib.parse, random
from pathlib import Path
import requests, edge_tts
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
OUT = ROOT / "output"; OUT.mkdir(exist_ok=True)
USED = ROOT / "used.json"
VOICE = os.getenv("TTS_VOICE", "tr-TR-AhmetNeural")
MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
W, H, FPS = 1080, 1920, 30

# ---------- 1) konu seçimi ----------
def pick_anime():
    animes = json.loads((ROOT / "animes.json").read_text())
    used = json.loads(USED.read_text()) if USED.exists() else []
    pool = [a for a in animes if a not in used] or animes
    if not [a for a in animes if a not in used]: used = []
    choice = pool[0]
    USED.write_text(json.dumps(used + [choice], ensure_ascii=False, indent=1))
    return choice

# ---------- 2) senaryo (Gemini ücretsiz katman | Claude opsiyonel) ----------
PROMPT = """Sen bir Türk anime TikTok anlatıcısısın. "{anime}" animesinin hikayesini 45-55 saniyelik
dikey videoda anlat. Referans tarz: karanlık, merak uyandıran, kısa cümleli "bu hikayeyi biliyor muydun" anlatımı.
Kurallar:
- Dil: Türkçe. İlk cümle güçlü kanca. Son cümle yorum/takip çağrısı. Anime adını SÖYLEME ve yazma.
- Her sahnede vurgulanacak 1 kelimeyi *yıldız* içine al (ör. "Kızına *ihanet* etti").
- 9-11 sahne. Her sahne: "narration" (max 12 kelime) ve "visual" (İNGİLİZCE).
- TELİF KURALI (çok önemli): "visual" alanında isim, marka, stüdyo, ikonik kostüm/saç/amblem/silah GEÇMESİN.
  Karakterleri ARKETİP olarak tarif et: "a hulking silent giant", "a young girl with a green beanie" gibi YASAK
  (çok spesifik); onun yerine "a tall guardian figure", "a frightened girl kneeling", "two hooded kidnappers",
  "a lonely traveler" gibi genel arketipler kullan. Orijinal sahneyi birebir tarif etme, atmosferi ve duyguyu tarif et.
- Her "visual" şunu içersin: kompozisyon, ruh hali ve renk (warm orange / crimson / teal / cold white).
- Spoiler içeriyorsa "spoiler": true.
Sadece JSON döndür: {{"title":"...","spoiler":true,"hashtags":["#anime",...],"scenes":[{{"narration":"...","visual":"..."}}]}}"""

def write_script(anime):
    prompt = PROMPT.format(anime=anime)
    if os.getenv("GEMINI_API_KEY"):
        models = [m for m in [os.getenv("GEMINI_MODEL"), "gemini-3.7-flash", "gemini-3.8-flash", "gemini-3.6-flash"] if m]
        txt, last = None, ""
        for model in models:
            for attempt in range(4):
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    params={"key": os.environ["GEMINI_API_KEY"]}, timeout=180,
                    json={"contents": [{"parts": [{"text": prompt}]}],
                          "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}})
                if r.ok:
                    try:
                        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    except (KeyError, IndexError):
                        last = f"{model}: bos yanit {r.text[:300]}"
                    if txt: print("model:", model); break
                else:
                    last = f"{model}: HTTP {r.status_code} {r.text[:300]}"
                print("UYARI", last)
                if r.status_code in (429, 500, 503) or r.ok:
                    time.sleep(10 * (attempt + 1))
                else:
                    break
            if txt: break
        if txt is None:
            raise RuntimeError("Gemini cevap vermedi. Son hata: " + last)
    else:
        from anthropic import Anthropic
        txt = Anthropic().messages.create(model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"),
            max_tokens=2500, messages=[{"role": "user", "content": prompt}]).content[0].text
    return json.loads(re.search(r"\{.*\}", txt, re.S).group(0))

# ---------- 3) ses + kelime zamanlaması ----------
async def tts(text, path):
    kw = dict(rate="+8%")
    try: comm = edge_tts.Communicate(text, VOICE, boundary="WordBoundary", **kw)
    except TypeError: comm = edge_tts.Communicate(text, VOICE, **kw)
    events = []
    with open(path, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                events.append((ch["offset"] / 1e7, ch["duration"] / 1e7, ch["text"]))
    return events

def duration(path):
    o = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "csv=p=0", str(path)])
    return float(o.strip())

# ---------- 4) görsel ----------
def fallback_image(text, path):
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    c1, c2 = random.choice([((20,10,50),(120,30,90)), ((5,30,60),(20,120,140)), ((40,10,10),(150,60,30))])
    for y in range(H):
        t = y / H; d.line([(0, y), (W, y)], fill=tuple(int(c1[i]*(1-t)+c2[i]*t) for i in range(3)))
    img.save(path)

STYLE = ("flat 2D vector poster illustration, solid black silhouette figures with tiny glowing white eyes, "
         "layered city skyline silhouettes, bold gradient background, strong rim light, high contrast, "
         "minimalist, no text, no logo, vertical. Scene: ")

def make_image(prompt, path):
    prompt = STYLE + prompt
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt) +
           f"?width={W}&height={H}&nologo=true&seed={random.randint(1,10**6)}")
    for _ in range(3):
        try:
            r = requests.get(url, timeout=120)
            if r.ok and r.headers.get("content-type", "").startswith("image"):
                path.write_bytes(r.content); return
        except requests.RequestException:
            time.sleep(3)
    fallback_image(prompt, path)

# ---------- 5) altyazı (ASS) ----------
def ts(t):
    return f"{int(t//3600)}:{int(t%3600//60):02d}:{t%60:05.2f}"

def tr_upper(s):
    return s.replace("i", "İ").replace("ı", "I").upper()

def norm(w):
    return re.sub(r"\W+", "", w.lower())

def make_ass(raw, events, dur, path, spoiler=False):
    marked = {norm(w) for w in re.findall(r"\*([^*]+)\*", raw)}
    clean = raw.replace("*", "")
    if not events:  # zamanlama yoksa karakter uzunluğuna göre dağıt
        ws = clean.split(); tot = sum(len(w) + 1 for w in ws); t = 0.0; events = []
        for w in ws:
            d = dur * (len(w) + 1) / tot; events.append((t, d, w)); t += d
    groups = [events[i:i + 3] for i in range(0, len(events), 3)]
    lines = []
    for gi, g in enumerate(groups):
        start = g[0][0]; end = groups[gi + 1][0][0] if gi + 1 < len(groups) else dur
        txt = " ".join(("{\\c&H3030FF&}%s{\\c&HFFFFFF&}" if norm(w[2]) in marked else "%s") % tr_upper(w[2]) for w in g)
        lines.append(f"Dialogue: 0,{ts(start)},{ts(end)},Default,,0,0,0,,{txt}")
    if spoiler:
        lines.append(f"Dialogue: 1,{ts(0)},{ts(min(dur, 4))},Badge,,0,0,0,,  SPOILER  ")
    path.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,Italic,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV
Style: Default,Noto Sans,84,&H00FFFFFF,&H00000000,&H00000000,1,0,1,7,3,5,60,60,0
Style: Badge,Noto Sans,46,&H00FFFFFF,&H002020D0,&H002020D0,1,0,3,10,0,8,0,0,260
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
""" + "\n".join(lines), encoding="utf-8")

# ---------- 6) sahne klibi + birleştirme ----------
def render_scene(img, audio, ass, dur, out):
    frames = int(dur * FPS) + 5
    vf = (f"scale={W*3//2}:{H*3//2},zoompan=z='min(zoom+0.0007,1.2)':d={frames}:"
          f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},ass={ass.name}")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(img), "-i", str(audio), "-vf", vf,
                    "-t", f"{dur:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-ar", "44100", "-shortest", str(out)], check=True, cwd=ass.parent)

def build_video(anime, data, idx):
    work = OUT / f"work_{idx}"; work.mkdir(exist_ok=True); clips = []
    for i, s in enumerate(data["scenes"]):
        a, im, ass, clip = (work / f"{i}.mp3", work / f"{i}.jpg", work / f"{i}.ass", work / f"{i}.mp4")
        ev = asyncio.run(tts(s["narration"].replace("*", ""), a)); d = duration(a) + 0.25
        make_image(s["visual"], im)
        make_ass(s["narration"], ev, d, ass, spoiler=(i == 0 and data.get("spoiler", False)))
        render_scene(im, a, ass, d, clip); clips.append(clip)
    lst = work / "list.txt"; lst.write_text("".join(f"file '{c.name}'\n" for c in clips))
    final = OUT / f"{time.strftime('%Y%m%d')}_{idx}_{re.sub(r'\W+','_',anime)}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "list.txt",
                    "-c", "copy", str(final)], check=True, cwd=work)
    caption = data["title"] + "\n" + " ".join(data.get("hashtags", []))
    final.with_suffix(".txt").write_text(caption, encoding="utf-8")
    return final, caption

# ---------- 7) teslim ----------
def deliver(video, caption):
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if tok and chat:
        with open(video, "rb") as f:
            requests.post(f"https://api.telegram.org/bot{tok}/sendVideo",
                          data={"chat_id": chat, "caption": caption[:1000]}, files={"video": f}, timeout=300)
    # TikTok Content Posting API entegrasyonu için README'ye bak.

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    for k in range(1, n + 1):
        anime = pick_anime(); print("→", anime)
        data = write_script(anime)
        video, cap = build_video(anime, data, k); deliver(video, cap); print("✓", video)

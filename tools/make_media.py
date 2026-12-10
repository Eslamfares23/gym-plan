#!/usr/bin/env python3
"""يبني timer.mp3 (نغمة فترات) و timer.mp4 (عدّاد بلانك) لصفحة حديد."""
import math
import os
import struct
import subprocess
import urllib.request
import wave

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT_URL = ("https://raw.githubusercontent.com/notofonts/noto-fonts/main/"
            "hinted/ttf/NotoKufiArabic/NotoKufiArabic-Bold.ttf")
ARABIC_FONT = os.path.join(HERE, "NotoKufiArabic-Bold.ttf")
FALLBACK_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def arabic_font_ready():
    if os.path.exists(ARABIC_FONT):
        return True
    try:
        urllib.request.urlretrieve(FONT_URL, ARABIC_FONT)
        return True
    except Exception as exc:  # noqa: BLE001
        print("font download failed, falling back to DejaVu:", exc)
        return False


def font(size, arabic):
    path = ARABIC_FONT if arabic else FALLBACK_FONT
    try:
        return ImageFont.truetype(path, size)
    except Exception:  # noqa: BLE001
        return ImageFont.load_default()


def build_audio():
    sr, dur = 22050, 30.0
    n = int(dur * sr)
    buf = [0.0] * n

    def beep(start, length, freq, amp=0.32):
        i0, i1 = int(start * sr), min(n, int((start + length) * sr))
        fade = int(0.008 * sr)
        for i in range(i0, i1):
            env = 1.0
            if i - i0 < fade:
                env = (i - i0) / fade
            if i1 - i < fade:
                env = min(env, (i1 - i) / fade)
            buf[i] += amp * env * math.sin(2 * math.pi * freq * (i - i0) / sr)

    for t in (0.0, 10.0, 20.0):
        beep(t, 0.15, 880)
    for t in (25.0, 26.0, 27.0, 28.0):
        beep(t, 0.12, 1240, 0.28)
    beep(29.0, 0.95, 1560, 0.34)

    wav_path = os.path.join(ROOT, "timer.wav")
    with wave.open(wav_path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32000)) for x in buf))

    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", wav_path,
                    "-codec:a", "libmp3lame", "-b:a", "96k",
                    os.path.join(ROOT, "timer.mp3")], check=True)
    os.remove(wav_path)


def build_video():
    arabic = arabic_font_ready()
    size, out_size, fps, dur = 960, 480, 12, 30
    total = fps * dur
    f_big = font(220, arabic)
    f_label = font(44, arabic)
    f_top = font(36, arabic)

    base = Image.new("RGB", (size, size), (11, 13, 17))
    px = base.load()
    cx, cy = size / 2, size * 0.52
    for y in range(0, size, 2):
        for x in range(0, size, 2):
            d = math.hypot(x - cx, y - cy) / (size * 0.75)
            k = max(0.0, 1 - d)
            colour = (int(11 + 16 * k), int(13 + 22 * k), int(17 + 30 * k))
            for yy in (y, y + 1):
                for xx in (x, x + 1):
                    if xx < size and yy < size:
                        px[xx, yy] = colour

    radius = 280
    box = [cx - radius, cy - radius, cx + radius, cy + radius]
    frames_dir = os.path.join(ROOT, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    def centre_text(d, text, fnt, y, fill):
        b = d.textbbox((0, 0), text, font=fnt)
        d.text((cx - (b[0] + b[2]) / 2, y - (b[1] + b[3]) / 2), text, font=fnt, fill=fill)

    for i in range(total):
        remain = max(0.0, dur - i / fps)
        img = base.copy()
        d = ImageDraw.Draw(img)
        d.ellipse(box, outline=(37, 45, 58), width=32)
        if remain > 0:
            d.arc(box, start=-90, end=-90 + 360 * (remain / dur), fill=(198, 242, 78), width=32)
        secs = int(math.ceil(remain))
        digits = str(secs).translate(AR) if arabic else str(secs)
        centre_text(d, digits, f_big, cy - 10, (238, 242, 247))
        if arabic:
            centre_text(d, "ثانية", f_label, cy + 150, (198, 242, 78))
            centre_text(d, "مؤقت البلانك", f_top, 70, (152, 164, 180))
        img.resize((out_size, out_size), Image.LANCZOS).save(os.path.join(frames_dir, "f%04d.png" % i))

    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-framerate", str(fps), "-i", os.path.join(frames_dir, "f%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26",
                    "-movflags", "+faststart", os.path.join(ROOT, "timer.mp4")], check=True)
    for name in os.listdir(frames_dir):
        os.remove(os.path.join(frames_dir, name))
    os.rmdir(frames_dir)


if __name__ == "__main__":
    build_audio()
    build_video()
    print("timer.mp3 and timer.mp4 ready")

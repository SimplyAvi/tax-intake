"""Makes the narrated video of the VPN end-to-end test from what journey.py left in the evidence folder:  video.py --evidence DIR --tts-python PATH
DIR/videos/<person>.webm are the five browsers' recordings and DIR/chapters.json says when each chapter of the journey ran and what the narrator says about it.
Each chapter becomes one scene: the five browsers side by side (an idle browser shows its last picture), a sixth tile saying who is who, the narration as a caption, and
the voice: Kokoro (tools/narrate_kokoro.py, the human-sounding voice already on this Mac), never a system voice. A chapter that ran longer than its narration is sped up and
labelled with the factor. Writes DIR/narrated-vpn-e2e.mp4 and DIR/narrated-vpn-e2e.vtt."""
import argparse
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
W, H, TW, TH = 1920, 1080, 640, 360
ROLE = {"amara": "administrator", "pat": "preparer", "riley": "reviewer", "morgan": "auditor", "mallory": "outsider, no VPN"}
ORDER = ["amara", "pat", "riley", "morgan", "mallory"]
BG, INK, MUTED, ACCENT = (15, 23, 32), (236, 241, 247), (150, 165, 182), (92, 200, 160)
FONTS = ["/System/Library/Fonts/Avenir Next.ttc", "/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Geneva.ttf"]


def font(size: int) -> ImageFont.FreeTypeFont:
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def run(*cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit(f"{cmd[0]} failed: {r.stderr[-1500:]}")
    return r.stdout


def duration(path: Path) -> float:
    return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path).strip())


def overlay_png(path: Path, title: str, narration: str, step: str, speed: float, who: str) -> None:
    """Names over each browser, the who-is-who tile, and the caption band; transparent where the browsers show."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, name in enumerate(ORDER):
        x, y = (i % 3) * TW, (i // 3) * TH
        d.rectangle([x, y, x + TW - 1, y + TH - 1], outline=(40, 52, 66, 255), width=2)
        d.rounded_rectangle([x + 10, y + 10, x + 10 + 14 + 13 * len(f"{name}  {ROLE[name]}"), y + 44], radius=8, fill=(15, 23, 32, 215))
        d.text((x + 20, y + 15), name, font=font(22), fill=INK)
        d.text((x + 20 + 13 * len(name) + 8, y + 18), ROLE[name], font=font(18), fill=ACCENT if name != "mallory" else (230, 150, 110))
    x, y = 2 * TW, TH  # the sixth tile
    d.rectangle([x, y, x + TW, y + TH], fill=BG + (255,))
    d.text((x + 28, y + 26), "The firm's private network", font=font(28), fill=INK)
    lines = ["Four laptops, each with its own VPN client,", "reach one server over the VPN only.", "", "443   staff: intake app and chat page", "8443  administrators only", "", "The outsider has no VPN client."]
    for n, line in enumerate(lines):
        d.text((x + 28, y + 80 + n * 32), line, font=font(21), fill=MUTED if n < 3 or n == 6 else INK)
    d.rectangle([0, 2 * TH, W, H], fill=BG + (255,))
    d.text((48, 2 * TH + 26), step, font=font(22), fill=ACCENT)
    d.text((48, 2 * TH + 58), title, font=font(40), fill=INK)
    for n, line in enumerate(textwrap.wrap(narration, 118)[:5]):
        d.text((48, 2 * TH + 118 + n * 34), line, font=font(26), fill=(205, 214, 224))
    if speed >= 1.5:
        d.text((W - 360, 2 * TH + 26), f"shown {speed:.0f} times faster", font=font(22), fill=(230, 190, 100))
    im.save(path)


def card_png(path: Path, title: str, lines: list[str]) -> None:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((140, 330), title, font=font(64), fill=INK)
    for n, line in enumerate(lines):
        d.text((140, 450 + n * 46), line, font=font(32), fill=MUTED)
    im.save(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", type=Path, required=True)
    ap.add_argument("--tts-python", required=True)
    ap.add_argument("--voice", default="af_heart")
    a = ap.parse_args()
    ev = a.evidence
    meta = json.loads((ev / "chapters.json").read_text())
    work = ev / "video-work"
    work.mkdir(exist_ok=True)
    chapters = meta["chapters"]
    intro = {"id": "intro", "title": "Five people, one private server", "narration": "This is an automated test, run on one computer. Five people use the firm's two apps, the intake app and a private chat page, over the firm's own VPN, the way they would in the office. Nothing here is on the internet."}
    outro = {"id": "outro", "title": "What the test proved", "narration": "Every person reached only what their role allows. The outsider reached nothing. The client database came back locked after the nightly restart, and an administrator opened it over the VPN. Nothing was deployed to Amazon."}
    scenes = [intro] + chapters + [outro]
    jobs = [{"text": s["narration"], "out": str(work / f"{s['id']}.wav")} for s in scenes]
    (work / "jobs.json").write_text(json.dumps(jobs))
    run(a.tts_python, ROOT / "tools" / "narrate_kokoro.py", work / "jobs.json", "--voice", a.voice)

    segs, vtt, clock = [], ["WEBVTT", ""], 0.0
    for n, s in enumerate(scenes):
        wav = work / f"{s['id']}.wav"
        narr = duration(wav)
        out = work / f"seg-{n:02d}.mp4"
        step = "" if s["id"] in ("intro", "outro") else f"Step {n} of {len(chapters)}"
        if s["id"] in ("intro", "outro"):
            D = narr + 1.6
            card = work / f"card-{s['id']}.png"
            card_png(card, s["title"], textwrap.wrap(s["narration"], 90))
            run("ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{D:.2f}", "-r", "24", "-i", card, "-i", wav, "-filter_complex", "[1:a]adelay=700|700,apad[a]",
                "-map", "0:v", "-map", "[a]", "-t", f"{D:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "veryfast", "-c:a", "aac", "-b:a", "128k", out)
        else:
            span = s["end"] - s["start"]
            D = max(narr + 1.6, min(span, 30.0))
            speed = max(span / D, 1.0)
            ovl = work / f"overlay-{s['id']}.png"
            overlay_png(ovl, s["title"], s["narration"], step, speed, "")
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", f"{D:.2f}", "-r", "24", "-i", f"color=c=0x0f1720:s={W}x{H}"]
            for p in ORDER:
                off = max(s["start"] - meta["video_started"][p], 0.0)
                cmd += ["-ss", f"{off:.2f}", "-t", f"{span:.2f}", "-i", ev / "videos" / f"{p}.webm"]
            cmd += ["-loop", "1", "-t", f"{D:.2f}", "-r", "24", "-i", ovl, "-i", wav]
            fc = []
            for i in range(5):
                fc.append(f"[{i + 1}:v]setpts=(PTS-STARTPTS)/{speed:.3f},fps=24,scale={TW}:{TH}:force_original_aspect_ratio=decrease,pad={TW}:{TH}:(ow-iw)/2:(oh-ih)/2:color=0x0f1720,"
                          f"tpad=stop_mode=clone:stop_duration={D:.2f}[t{i}]")
            chain, prev = [], "0:v"
            for i in range(5):
                chain.append(f"[{prev}][t{i}]overlay={(i % 3) * TW}:{(i // 3) * TH}:eof_action=pass[o{i}]")
                prev = f"o{i}"
            chain.append(f"[{prev}][6:v]overlay=0:0[v]")
            fc += chain + ["[7:a]adelay=700|700,apad[a]"]
            cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-t", f"{D:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "veryfast",
                    "-c:a", "aac", "-b:a", "128k", out]
            run(*cmd)
        segs.append(out)
        ts = lambda t: f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{t % 60:06.3f}"
        vtt += [f"{ts(clock + 0.7)} --> {ts(clock + 0.7 + narr)}", s["narration"], ""]
        clock += duration(out)
    (work / "list.txt").write_text("".join(f"file '{p}'\n" for p in segs))
    final = ev / "narrated-vpn-e2e.mp4"
    run("ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", work / "list.txt", "-c", "copy", "-movflags", "+faststart", final)
    (ev / "narrated-vpn-e2e.vtt").write_text("\n".join(vtt))
    print(f"video: {final} ({duration(final):.0f} s, {final.stat().st_size / 1e6:.1f} MB), captions {ev / 'narrated-vpn-e2e.vtt'}")


main()

"""FFmpeg editing engine: trim, format (9:16/16:9/1:1), zoom, patti/headline,
captions burn, music mix, photo+voice video, thumbnail frame.
Sab free/local hai, koi paid service nahi.
"""
import os
import subprocess
import tempfile

FORMATS = {
    "9:16 Reel/Shorts (1080x1920)": (1080, 1920),
    "16:9 YouTube (1920x1080)": (1920, 1080),
    "1:1 Square (1080x1080)": (1080, 1080),
    "9:16 Chhota/Reel halka (720x1280)": (720, 1280),
    "16:9 Halka (1280x720)": (1280, 720),
}

_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def _font():
    for f in _FONT_CANDIDATES:
        if os.path.exists(f):
            return f
    return None


def probe_duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path], text=True)
    return float(out.strip())


def _run(cmd, cwd=None):
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if p.returncode != 0:
        tail = "\n".join((p.stderr or "").strip().splitlines()[-6:])
        raise RuntimeError(f"FFmpeg fail:\n{tail}")
    return p


def _srt_time(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def make_srt(lines, duration):
    """Caption lines ko video ki lambai me barabar baant kar SRT banao."""
    lines = [l.strip() for l in lines if l.strip()]
    if not lines or duration <= 0:
        return ""
    step = duration / len(lines)
    parts = []
    for i, line in enumerate(lines):
        parts.append(f"{i+1}\n{_srt_time(i*step)} --> {_srt_time((i+1)*step)}\n{line}\n")
    return "\n".join(parts)


def _headline_filter(td, headline, width, height, position="neeche"):
    """Transparent kaali patti + patli safed line + bada headline text."""
    if not headline.strip():
        return ""
    txt = os.path.join(td, "headline.txt")
    with open(txt, "w", encoding="utf-8") as f:
        f.write(headline.strip())
    font = _font()
    font_arg = f"fontfile={font}:" if font else ""
    size = max(34, int(width * 0.052))
    if position == "upar":
        box_y, line_y, text_y = 0, 108, 26
    else:
        box_y, line_y, text_y = height - 110, height - 112, height - 84
    return (
        f",drawbox=y={box_y}:w=iw:h=110:color=black@0.45:t=fill"
        f",drawbox=y={line_y}:w=iw:h=2:color=white:t=fill"
        f",drawtext={font_arg}textfile={txt}:fontsize={size}:fontcolor=white:"
        f"borderw=2:bordercolor=black:x=(w-text_w)/2:y={text_y}")


def _caption_filter(td, caption_lines, duration, width, height):
    srt = make_srt(caption_lines, duration)
    if not srt:
        return ""
    path = os.path.join(td, "captions.srt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(srt)
    # SRT ka PlayRes 288 hota hai, isliye size/margin usi hisab se
    size = max(9, int(width * 0.055 * 288 / height))
    # cwd=td se chalega, isliye sirf file naam (path escaping ki dikkat nahi)
    style = (f"FontName=Noto Sans Devanagari,FontSize={size},Bold=1,"
             "PrimaryColour=&HFFFFFF,OutlineColour=&H000000,Outline=2,"
             f"Alignment=2,MarginV={max(20, int(150 * 288 / height))}")
    return (f",subtitles=captions.srt:original_size={width}x{height}"
            f":force_style='{style}'")


def _fit_chain(width, height, zoom=1.0):
    """Crop karke poora frame bharo; zoom>1 matlab beech se bada karo."""
    zoom = max(1.0, min(float(zoom), 2.5))
    chain = ""
    if zoom > 1.01:
        chain += f"crop=iw/{zoom:.3f}:ih/{zoom:.3f},"
    chain += (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
              f"crop={width}:{height},setsar=1,fps=30")
    return chain


def edit_video(video_path, out_path, fmt="9:16 Reel/Shorts (1080x1920)",
               trim_start=0.0, trim_end=None, zoom=1.0, headline="",
               headline_pos="neeche", caption_lines=None, music_path=None,
               music_volume=0.15, original_volume=1.0, blur_bg=False):
    """Upload ki hui video edit karo. Output MP4 path wapas."""
    width, height = FORMATS[fmt]
    total = probe_duration(video_path)
    start = max(0.0, float(trim_start or 0))
    end = total if not trim_end else min(float(trim_end), total)
    if end - start < 0.5:
        raise ValueError("Trim galat hai: end, start se kam se kam 0.5 second aage rakho.")
    duration = end - start

    with tempfile.TemporaryDirectory() as td:
        extra = _headline_filter(td, headline, width, height, headline_pos)
        extra += _caption_filter(td, caption_lines or [], duration, width, height)

        cmd = ["ffmpeg", "-y", "-ss", str(start), "-i", os.path.abspath(video_path)]
        if music_path:
            cmd += ["-stream_loop", "-1", "-i", os.path.abspath(music_path)]

        if blur_bg:
            # Poori video dikhe, khaali jagah par dhundla background (Reel style)
            vf = (f"[0:v]split=2[bg][fg];"
                  f"[bg]{_fit_chain(width, height, zoom)},boxblur=20:5[bgb];"
                  f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs];"
                  f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2{extra}[v]")
        else:
            vf = f"[0:v]{_fit_chain(width, height, zoom)}{extra}[v]"

        if music_path:
            fc = (f"{vf};[0:a]volume={original_volume}[a1];"
                  f"[1:a]volume={music_volume}[a2];"
                  "[a1][a2]amix=inputs=2:duration=first:dropout_transition=0[a]")
            maps = ["-map", "[v]", "-map", "[a]"]
        else:
            fc = f"{vf};[0:a]volume={original_volume}[a]"
            maps = ["-map", "[v]", "-map", "[a]"]

        cmd += ["-filter_complex", fc] + maps + [
            "-t", str(duration), "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-c:a", "aac", "-b:a", "160k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            os.path.abspath(out_path)]
        try:
            _run(cmd, cwd=td)
        except RuntimeError:
            # Video me awaaz na ho to bina original audio ke dubara try
            if music_path:
                fc2 = (f"{vf};[1:a]volume={max(music_volume, 0.5)}[a]")
                cmd2 = cmd[:]
                cmd2[cmd2.index("-filter_complex") + 1] = fc2
                _run(cmd2, cwd=td)
            else:
                cmd2 = [c for c in cmd]
                i = cmd2.index("-filter_complex")
                cmd2[i + 1] = vf
                j = cmd2.index("[a]")
                cmd2[j - 1:j + 1] = ["-an"]
                _run(cmd2, cwd=td)
    return out_path


def photos_to_video(photos, voice_path, out_path,
                    fmt="9:16 Reel/Shorts (1080x1920)", music_path=None,
                    music_volume=0.12, headline="", headline_pos="neeche",
                    caption_lines=None, zoom_effect=True, max_seconds=300):
    """Photos (narration order) + voice (+music) se video. Photo har ~5 sec badlegi,
    zoom effect (Ken Burns) ke saath. Lambai = voice ki lambai (max 5 minute)."""
    if not photos:
        raise ValueError("Kam se kam 1 photo do.")
    if len(photos) > 40:
        raise ValueError("Ek baar me zyada se zyada 40 photo do (free CPU limit).")
    width, height = FORMATS[fmt]
    duration = min(probe_duration(voice_path), max_seconds)
    per = duration / len(photos)

    with tempfile.TemporaryDirectory() as td:
        cmd = ["ffmpeg", "-y"]
        for p in photos:
            cmd += ["-loop", "1", "-t", str(per), "-i", os.path.abspath(p)]
        voice_idx = len(photos)
        cmd += ["-i", os.path.abspath(voice_path)]
        music_idx = None
        if music_path:
            music_idx = voice_idx + 1
            cmd += ["-stream_loop", "-1", "-i", os.path.abspath(music_path)]

        frames = max(1, int(per * 30))
        chains = []
        for i in range(len(photos)):
            base = (f"scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
                    f"crop={width*2}:{height*2}")
            if zoom_effect:
                base += (f",zoompan=z='min(zoom+0.0012,1.18)':d={frames}:"
                         f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                         f"s={width}x{height}:fps=30")
            else:
                base += f",scale={width}:{height},fps=30"
            chains.append(f"[{i}:v]{base},setsar=1[v{i}]")
        concat_in = "".join(f"[v{i}]" for i in range(len(photos)))
        extra = _headline_filter(td, headline, width, height, headline_pos)
        extra += _caption_filter(td, caption_lines or [], duration, width, height)
        fc = ";".join(chains) + f";{concat_in}concat=n={len(photos)}:v=1:a=0{extra}[v]"
        if music_path:
            fc += (f";[{voice_idx}:a]volume=1[a1];"
                   f"[{music_idx}:a]volume={music_volume}[a2];"
                   "[a1][a2]amix=inputs=2:duration=first:dropout_transition=0[a]")
        else:
            fc += f";[{voice_idx}:a]volume=1[a]"

        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
                "-t", str(duration), "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "23", "-c:a", "aac", "-b:a", "160k",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                os.path.abspath(out_path)]
        _run(cmd, cwd=td)
    return out_path


def make_thumbnail(video_path, out_path, at_second=1.0,
                   fmt="16:9 YouTube (1920x1080)", headline=""):
    """Video ke ek frame se thumbnail (JPG), upar/neeche headline patti ke saath."""
    width, height = FORMATS[fmt]
    total = probe_duration(video_path)
    at = max(0.0, min(float(at_second), max(0.0, total - 0.1)))
    with tempfile.TemporaryDirectory() as td:
        vf = _fit_chain(width, height) + _headline_filter(
            td, headline, width, height, "neeche")
        _run(["ffmpeg", "-y", "-ss", str(at), "-i", os.path.abspath(video_path),
              "-frames:v", "1", "-vf", vf, "-q:v", "3",
              os.path.abspath(out_path)], cwd=td)
    return out_path

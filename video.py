"""FFmpeg video builder: photos + voice + music, 720p, up to 5 min, overlay text."""
import os, subprocess, tempfile

def build_video(photos, voice_path, music_path, headline, out_path, seconds_per_photo=5):
    """photos: list of image paths (narration order me). Voice duration = video duration (max 300s)."""
    if not photos: raise ValueError("Kam se kam 1 photo do")
    if not os.path.exists(voice_path): raise ValueError("Voice file nahi mili")
    dur = float(subprocess.check_output(
        ["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",voice_path]))
    dur = min(dur, 300)  # 5 minute limit
    n = max(1, int(dur // seconds_per_photo))
    seq = [photos[i % len(photos)] for i in range(n)]
    with tempfile.TemporaryDirectory() as td:
        lst = os.path.join(td, "list.txt")
        with open(lst, "w") as f:
            for p in seq:
                f.write(f"file '{os.path.abspath(p)}'\nduration {seconds_per_photo}\n")
            f.write(f"file '{os.path.abspath(seq[-1])}'\n")
        safe = headline.replace("'", "").replace(":", " ")
        vf = (f"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
              f"drawbox=y=ih-90:w=iw:h=90:color=black@0.45:t=fill,"
              f"drawbox=y=ih-92:w=iw:h=2:color=white:t=fill,"
              f"drawtext=text='{safe}':fontsize=44:fontcolor=white:borderw=2:x=30:y=30")
        cmd = ["ffmpeg","-y","-f","concat","-safe","0","-i",lst,"-i",voice_path]
        if music_path and os.path.exists(music_path):
            cmd += ["-stream_loop","-1","-i",music_path,
                    "-filter_complex",f"[0:v]{vf}[v];[1:a]volume=1[a1];[2:a]volume=0.12[a2];[a1][a2]amix=inputs=2:duration=first[a]",
                    "-map","[v]","-map","[a]"]
        else:
            cmd += ["-vf",vf,"-map","0:v","-map","1:a"]
        cmd += ["-t",str(dur),"-r","25","-c:v","libx264","-preset","veryfast","-crf","23",
                "-c:a","aac","-pix_fmt","yuv420p",out_path]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    return out_path

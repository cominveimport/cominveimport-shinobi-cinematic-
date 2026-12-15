#!/usr/bin/env python3
"""Assemble the SHINOBI 30s vertical reel. Requires ffmpeg and ffprobe."""
from __future__ import annotations
import argparse, json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/timeline.json")
    parser.add_argument("--output", default="renders/shinobi-review.mp4")
    parser.add_argument("--allow-missing-audio", action="store_true")
    args = parser.parse_args()
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("ERROR: instala FFmpeg y asegúrate de que ffmpeg/ffprobe estén en PATH.", file=sys.stderr)
        return 2
    cfg = json.loads((ROOT / args.config).read_text(encoding="utf-8"))
    fmt = cfg["format"]
    scenes = cfg["scenes"]
    missing = [s["file"] for s in scenes if not (ROOT / s["file"]).is_file()]
    if missing:
        print("Faltan clips fuente; no se generó un vídeo ficticio:")
        for item in missing: print(f" - {item}")
        print("Añade los cuatro clips de escena indicados y vuelve a ejecutar el render.")
        return 3
    audio = cfg.get("audio", {})
    voice = ROOT / audio.get("voice", "")
    music = ROOT / audio.get("music", "")
    if not args.allow_missing_audio and (not voice.is_file() or not music.is_file()):
        print("Falta narration.wav o music.wav. Usa --allow-missing-audio solo para una previsualización muda.")
        return 4
    out = ROOT / args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / "_segments"
    tmp.mkdir(exist_ok=True)
    segment_paths = []
    w, h, fps = fmt["width"], fmt["height"], fmt["fps"]
    for idx, scene in enumerate(scenes):
        src = ROOT / scene["file"]
        dst = tmp / f"{idx:02d}.mp4"
        dur = float(scene["duration"])
        vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
              f"crop={w}:{h},setsar=1,fps={fps},format=yuv420p")
        run(["ffmpeg","-y","-i",str(src),"-t",str(dur),"-an","-vf",vf,
             "-c:v","libx264","-preset","medium","-crf","18","-r",str(fps),str(dst)])
        segment_paths.append(dst)
    concat = tmp / "concat.txt"
    concat.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in segment_paths), encoding="utf-8")
    silent = tmp / "picture.mp4"
    run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy",str(silent)])
    if voice.is_file() and music.is_file():
        run(["ffmpeg","-y","-i",str(silent),"-i",str(voice),"-i",str(music),
             "-filter_complex",f"[1:a]volume={audio.get('voice_gain',1.0)}[v];[2:a]volume={audio.get('music_gain',0.22)},afade=t=out:st=28:d=2[m];[v][m]amix=inputs=2:duration=longest:dropout_transition=2[a]",
             "-map","0:v:0","-map","[a]","-t",str(fmt["duration_seconds"]),
             "-c:v","copy","-c:a","aac","-b:a","192k","-movflags","+faststart",str(out)])
    else:
        run(["ffmpeg","-y","-i",str(silent),"-t",str(fmt["duration_seconds"]),
             "-c:v","copy","-an","-movflags","+faststart",str(out)])
    print(f"RENDER OK: {out}")
    print(f"Formato: {w}x{h} @ {fps} fps | duración objetivo: {fmt['duration_seconds']} s")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Assemble the SHINOBI vertical reel with FFmpeg.

Requires Python 3.10+ and FFmpeg/ffprobe. Scene titles and subtitles are
rendered from config/timeline.json; source media is never fabricated.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RenderError(Exception):
    """A user-correctable project or media error."""


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def load_config(path: Path) -> dict:
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RenderError(f"No se pudo leer la configuración {path}: {exc}") from exc

    fmt = cfg.get("format", {})
    scenes = cfg.get("scenes")
    required_format = ("width", "height", "fps", "duration_seconds")
    if any(k not in fmt for k in required_format):
        raise RenderError("format debe definir width, height, fps y duration_seconds.")
    if any(not isinstance(fmt[k], (int, float)) or fmt[k] <= 0 for k in required_format):
        raise RenderError("Las dimensiones, fps y duración deben ser números positivos.")
    if fmt["width"] % 2 or fmt["height"] % 2:
        raise RenderError("width y height deben ser pares para codificación H.264.")
    if not isinstance(scenes, list) or not scenes:
        raise RenderError("scenes debe contener al menos una escena.")

    total = 0.0
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict) or not scene.get("file"):
            raise RenderError(f"Escena {index}: falta la ruta del archivo.")
        duration = scene.get("duration")
        if not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
            raise RenderError(f"Escena {index}: duration debe ser positiva.")
        total += duration

    target = float(fmt["duration_seconds"])
    if not math.isclose(total, target, rel_tol=0, abs_tol=0.05):
        raise RenderError(
            f"Las escenas suman {total:g} s, pero duration_seconds indica {target:g} s."
        )
    audio = cfg.get("audio", {})
    for key in ("voice_gain", "music_gain"):
        if key in audio and (not isinstance(audio[key], (int, float)) or audio[key] < 0):
            raise RenderError(f"audio.{key} debe ser un número no negativo.")
    return cfg


def safe_project_path(value: str) -> Path:
    path = (ROOT / value).resolve()
    if path != ROOT and ROOT not in path.parents:
        raise RenderError(f"Ruta fuera del proyecto no permitida: {value}")
    return path


def ffmpeg_filter_path(path: Path) -> str:
    # FFmpeg filter arguments use ':' and '\\' as special characters.
    return str(path.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def build_video_filter(width: int, height: int, fps: int, title_file: Path, subtitle_file: Path) -> str:
    title = ffmpeg_filter_path(title_file)
    subtitle = ffmpeg_filter_path(subtitle_file)
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,fps={fps},format=yuv420p,"
        f"drawtext=textfile='{title}':fontcolor=white:fontsize=h*0.052:"
        f"x=(w-text_w)/2:y=h*0.12:box=1:boxcolor=black@0.48:boxborderw=22,"
        f"drawtext=textfile='{subtitle}':fontcolor=white:fontsize=h*0.027:"
        f"x=(w-text_w)/2:y=h*0.82:box=1:boxcolor=black@0.48:boxborderw=16:"
        f"line_spacing=8"
    )


def probe_video(path: Path) -> None:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    )
    if not result.stdout.strip():
        raise RenderError(f"El archivo no contiene una pista de vídeo: {path.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render SHINOBI 9:16 / 30 fps.")
    parser.add_argument("--config", default="config/timeline.json")
    parser.add_argument("--output", default="renders/shinobi-review.mp4")
    parser.add_argument("--allow-missing-audio", action="store_true",
                        help="Permite renderizar con una o ambas pistas de audio ausentes.")
    parser.add_argument("--validate-only", action="store_true",
                        help="Valida estructura y duración sin requerir medios ni FFmpeg.")
    args = parser.parse_args()

    try:
        cfg = load_config(safe_project_path(args.config))
        fmt = cfg["format"]
        if args.validate_only:
            print(f"CONFIG OK: {len(cfg['scenes'])} escenas | "
                  f"{fmt['width']}x{fmt['height']} @ {fmt['fps']} fps | "
                  f"{fmt['duration_seconds']} s")
            return 0

        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise RenderError("Instala FFmpeg y asegúrate de que ffmpeg/ffprobe estén en PATH.")

        scenes = cfg["scenes"]
        sources = [(scene, safe_project_path(scene["file"])) for scene in scenes]
        missing = [str(path.relative_to(ROOT)) for _, path in sources if not path.is_file()]
        if missing:
            raise RenderError("Faltan clips fuente:\n - " + "\n - ".join(missing))

        audio = cfg.get("audio", {})
        voice = safe_project_path(audio["voice"]) if audio.get("voice") else None
        music = safe_project_path(audio["music"]) if audio.get("music") else None
        voice = voice if voice and voice.is_file() else None
        music = music if music and music.is_file() else None
        if not args.allow_missing_audio and (voice is None or music is None):
            raise RenderError(
                "Falta narration.wav o music.wav. Añade ambas pistas o usa "
                "--allow-missing-audio para una revisión."
            )

        output = safe_project_path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        work = output.parent / "_segments"
        work.mkdir(exist_ok=True)
        width, height, fps = int(fmt["width"]), int(fmt["height"]), int(fmt["fps"])
        segments: list[Path] = []

        for index, (scene, source) in enumerate(sources):
            probe_video(source)
            title_file = work / f"{index:02d}-title.txt"
            subtitle_file = work / f"{index:02d}-subtitle.txt"
            title_file.write_text(str(scene.get("title", "")).strip(), encoding="utf-8")
            subtitle_file.write_text(str(scene.get("subtitle", "")).strip(), encoding="utf-8")
            destination = work / f"{index:02d}.mp4"
            vf = build_video_filter(width, height, fps, title_file, subtitle_file)
            run(["ffmpeg", "-hide_banner", "-y", "-i", str(source),
                 "-t", str(float(scene["duration"])), "-an", "-vf", vf,
                 "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                 "-r", str(fps), "-pix_fmt", "yuv420p", str(destination)])
            segments.append(destination)

        concat = work / "concat.txt"
        concat.write_text(
            "".join(f"file '{path.resolve().as_posix()}'\n" for path in segments),
            encoding="utf-8",
        )
        silent = work / "picture.mp4"
        run(["ffmpeg", "-hide_banner", "-y", "-f", "concat", "-safe", "0",
             "-i", str(concat), "-c", "copy", str(silent)])

        inputs = ["-i", str(silent)]
        filters: list[str] = []
        audio_labels: list[str] = []
        if voice:
            inputs += ["-i", str(voice)]
            filters.append(f"[1:a]aresample=48000,volume={audio.get('voice_gain', 1.0)}[voice]")
            audio_labels.append("[voice]")
        if music:
            inputs += ["-i", str(music)]
            audio_index = 2 if voice else 1
            filters.append(
                f"[{audio_index}:a]aresample=48000,volume={audio.get('music_gain', 0.22)},"
                f"afade=t=out:st={max(0.0, float(fmt['duration_seconds']) - 2):g}:d=2[music]"
            )
            audio_labels.append("[music]")

        command = ["ffmpeg", "-hide_banner", "-y", *inputs]
        if audio_labels:
            if len(audio_labels) == 2:
                filters.append("".join(audio_labels) + "amix=inputs=2:duration=longest:normalize=0[aout]")
                audio_map = "[aout]"
            else:
                filters.append(f"{audio_labels[0]}anull[aout]")
                audio_map = "[aout]"
            command += ["-filter_complex", ";".join(filters),
                        "-map", "0:v:0", "-map", audio_map, "-c:a", "aac", "-b:a", "192k"]
        else:
            command += ["-map", "0:v:0", "-an"]
        command += ["-t", str(fmt["duration_seconds"]), "-c:v", "copy",
                    "-movflags", "+faststart", str(output)]
        run(command)
        print(f"RENDER OK: {output.relative_to(ROOT)}")
        print(f"Formato: {width}x{height} @ {fps} fps | duración: {fmt['duration_seconds']} s")
        print(f"Audio: {'voz + música' if voice and music else 'voz' if voice else 'música' if music else 'sin audio'}")
        return 0
    except (RenderError, subprocess.CalledProcessError, OSError, KeyError, TypeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

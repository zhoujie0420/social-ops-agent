import argparse
import json
import math
import struct
import subprocess
import wave
from pathlib import Path


def generate_bgm(wav_path: Path, duration_sec: float, sample_rate: int = 44100) -> None:
    total_samples = int((duration_sec + 2.0) * sample_rate)
    # Soft ambient tech chord progression (Am - F - C - G) with subtle pulse
    chords = [
        (220.0, 261.63, 329.63),
        (174.61, 220.0, 261.63),
        (261.63, 329.63, 392.0),
        (196.0, 246.94, 293.66),
    ]
    bar_sec = 4.0
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        buf = bytearray()
        for n in range(total_samples):
            t = n / sample_rate
            chord_idx = int(t // bar_sec) % len(chords)
            freqs = chords[chord_idx]
            pad = sum(math.sin(2.0 * math.pi * f * t) for f in freqs) / len(freqs)
            # Gentle 2Hz rhythmic pulse envelope
            beat_phase = (t % 0.5) / 0.5
            pulse_env = math.exp(-5.0 * beat_phase)
            pulse = math.sin(2.0 * math.pi * (freqs[0] * 0.5) * t) * pulse_env * 0.35
            fade_in = min(1.0, t / 0.8)
            val = (pad * 0.45 + pulse) * fade_in * 0.25
            sample = max(-32767, min(32767, int(val * 32767)))
            buf.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(buf))


def probe_video(path: Path) -> str:
    return subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
            "-of",
            "json",
            str(path),
        ],
        text=True,
    )


REPO_ROOT = Path(__file__).resolve().parents[3]
DOUYIN_RUNTIME = REPO_ROOT / "runtime" / "douyin"

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--episode-dir",
        default=str(DOUYIN_RUNTIME / "drafts" / "ep01"),
    )
    parser.add_argument("--tail", type=float, default=0.18)
    args = parser.parse_args()

    ep_dir = Path(args.episode_dir)
    manifest = json.loads((ep_dir / "manifest.json").read_text(encoding="utf-8"))
    seg_dir = ep_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    concat_lines = []
    total_dur = 0.0
    for b in manifest["beats"]:
        bid = b["id"]
        dur = float(b["duration"]) + args.tail
        total_dur += dur
        seg_path = seg_dir / f"seg_{bid}.mp4"
        cmd = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            b["frame_path"],
            "-i",
            b["audio_path"],
            "-filter_complex",
            f"[0:v]scale=1080:1920:force_original_aspect_ratio=disable,fps=30,format=yuv420p[v];[1:a]apad=pad_dur={args.tail}[a]",
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-t",
            f"{dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "18",
            "-c:a",
            "aac",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-b:a",
            "192k",
            str(seg_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        concat_lines.append(f"file '{seg_path}'\n")
        print(f"Built segment {seg_path.name} ({dur:.3f}s)")

    concat_txt = seg_dir / "concat.txt"
    concat_txt.write_text("".join(concat_lines), encoding="utf-8")

    raw_mp4 = seg_dir / "voice_only.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c",
            "copy",
            str(raw_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    bgm_wav = ep_dir / "audio" / "bgm.wav"
    generate_bgm(bgm_wav, total_dur)

    final_mp4 = ep_dir / f"{manifest['episode']}_final.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_mp4),
            "-i",
            str(bgm_wav),
            "-filter_complex",
            "[0:a]volume=1.0[va];[1:a]volume=0.07[ba];[va][ba]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]",
            "-map",
            "0:v",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(final_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print("FINAL MP4:", final_mp4)
    print(probe_video(final_mp4))


if __name__ == "__main__":
    main()

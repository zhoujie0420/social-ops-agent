import argparse
import json
import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DOUYIN_RUNTIME = REPO_ROOT / "runtime" / "douyin"
ENGINE_DIR = Path(__file__).resolve().parent.parent / "video-engine"


def generate_bgm(wav_path: Path, duration_sec: float, sample_rate: int = 44100) -> None:
    total_samples = int((duration_sec + 4.0) * sample_rate)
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--episode-dir",
        default=str(DOUYIN_RUNTIME / "drafts" / "ep01"),
    )
    parser.add_argument("--output-name", default="")
    parser.add_argument("--preview-frame", type=int, default=45)
    args = parser.parse_args()

    ep_dir = Path(args.episode_dir).resolve()
    ep_json = ep_dir / "episode.json"
    mf_json = ep_dir / "manifest.json"
    ep = json.loads(ep_json.read_text(encoding="utf-8"))
    mf = json.loads(mf_json.read_text(encoding="utf-8"))

    # 1. Stage audio into public/audio and pass dynamic data via --props (never dirty tracked src/data/*.json)
    pub_audio = ENGINE_DIR / "public" / "audio"
    if pub_audio.exists():
        shutil.rmtree(pub_audio)
    pub_audio.mkdir(parents=True, exist_ok=True)

    audio_dir = ep_dir / "audio"
    bgm_wav = audio_dir / "bgm.wav"
    if not bgm_wav.exists():
        generate_bgm(bgm_wav, float(mf["total_audio_duration"]) + 3.0)
    for mp3 in audio_dir.glob("beat_*.mp3"):
        shutil.copy2(mp3, pub_audio / mp3.name)
    shutil.copy2(bgm_wav, pub_audio / "bgm.wav")

    frames_dir = ep_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    cover_out = frames_dir / "cover_vibemotion.png"
    preview_out = frames_dir / "preview_vibemotion.png"
    out_name = args.output_name or f"{ep['episode']}_final.mp4"
    video_out = ep_dir / out_name

    cover_props = ep_dir / ".remotion_cover_props.json"
    ep_props = ep_dir / ".remotion_episode_props.json"
    cover_props.write_text(
        json.dumps({"cover": ep.get("cover", {})}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ep_props.write_text(
        json.dumps(
            {"episode": ep, "manifest": mf, "tailSeconds": 0.08},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # 2. Render Cover still + mid-animation preview still + full kinetic MP4
    remotion_bin = str(ENGINE_DIR / "node_modules" / ".bin" / "remotion")
    try:
        subprocess.run(
            [
                remotion_bin,
                "still",
                "src/index.ts",
                "Cover",
                str(cover_out),
                f"--props={cover_props}",
            ],
            cwd=str(ENGINE_DIR),
            check=True,
        )
        subprocess.run(
            [
                remotion_bin,
                "still",
                "src/index.ts",
                "DouyinEpisode",
                str(preview_out),
                f"--frame={args.preview_frame}",
                f"--props={ep_props}",
            ],
            cwd=str(ENGINE_DIR),
            check=True,
        )
        subprocess.run(
            [
                remotion_bin,
                "render",
                "src/index.ts",
                "DouyinEpisode",
                str(video_out),
                f"--props={ep_props}",
                "--codec=h264",
                "--pixel-format=yuv420p",
                "--crf=20",
            ],
            cwd=str(ENGINE_DIR),
            check=True,
        )
    finally:
        for tmp_file in (cover_props, ep_props):
            tmp_file.unlink(missing_ok=True)
    print("RENDERED:", video_out)
    print(probe_video(video_out))


if __name__ == "__main__":
    main()

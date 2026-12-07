import argparse
import asyncio
import json
import subprocess
from pathlib import Path
import edge_tts


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return round(float(out), 3)


async def synthesize_beat(text: str, out_path: Path, voice: str, rate: str) -> None:
    try:
        comm = edge_tts.Communicate(text, voice=voice, rate=rate)
        await comm.save(str(out_path))
    except Exception:
        comm = edge_tts.Communicate(text, voice="zh-CN-YunxiNeural", rate=rate)
        await comm.save(str(out_path))


async def main_async(episode_dir: Path, voice: str, rate: str) -> None:
    ep_path = episode_dir / "episode.json"
    ep = json.loads(ep_path.read_text(encoding="utf-8"))
    audio_dir = episode_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    beats_manifest = []
    total = 0.0
    for beat in ep["beats"]:
        bid = beat["id"]
        out_mp3 = audio_dir / f"beat_{bid}.mp3"
        await synthesize_beat(beat["narration"], out_mp3, voice, rate)
        dur = probe_duration(out_mp3)
        total += dur
        beats_manifest.append(
            {
                "id": bid,
                "duration": dur,
                "audio_path": str(out_mp3),
                "frame_path": str(episode_dir / "frames" / f"beat_{bid}.png"),
                "narration": beat["narration"],
            }
        )
        print(f"beat_{bid}: {dur:.3f}s")

    manifest = {
        "episode": ep["episode"],
        "voice": voice,
        "rate": rate,
        "total_audio_duration": round(total, 3),
        "beats": beats_manifest,
    }
    manifest_path = episode_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Total narration audio: {total:.3f}s -> {manifest_path}")


REPO_ROOT = Path(__file__).resolve().parents[3]
DOUYIN_RUNTIME = REPO_ROOT / "runtime" / "douyin"

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--episode-dir",
        default=str(DOUYIN_RUNTIME / "drafts" / "ep01"),
    )
    parser.add_argument("--voice", default="zh-CN-YunjianNeural")
    parser.add_argument("--rate", default="+12%")
    args = parser.parse_args()
    asyncio.run(main_async(Path(args.episode_dir), args.voice, args.rate))


if __name__ == "__main__":
    main()

import argparse
import json
import subprocess
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent.parent / "video-engine"


def probe_image_size(path: Path) -> str:
    try:
        out = subprocess.check_output(
            ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
            text=True,
        )
        w = h = "?"
        for line in out.splitlines():
            if "pixelWidth:" in line:
                w = line.split(":", 1)[1].strip()
            elif "pixelHeight:" in line:
                h = line.split(":", 1)[1].strip()
        return f"{w}x{h}"
    except Exception:
        return "unknown"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render 1080x1440 (3:4) Xiaohongshu carousel PNG slides using Remotion."
    )
    parser.add_argument(
        "--deck-json",
        required=True,
        help="Path to xhs_deck.json describing slides.",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Output directory for slide_01.png .. slide_0N.png.",
    )
    args = parser.parse_args()

    deck_path = Path(args.deck_json).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    deck = json.loads(deck_path.read_text(encoding="utf-8"))
    slides = deck.get("slides", [])
    if not slides:
        raise ValueError("xhs_deck.json has no slides")

    props_file = out_dir / ".remotion_xhs_props.json"
    props_file.write_text(
        json.dumps({"deck": deck}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    remotion_bin = str(ENGINE_DIR / "node_modules" / ".bin" / "remotion")
    rendered = []
    try:
        for idx in range(len(slides)):
            out_png = out_dir / f"slide_{idx + 1:02d}.png"
            subprocess.run(
                [
                    remotion_bin,
                    "still",
                    "src/index.ts",
                    "XhsDeck",
                    str(out_png),
                    f"--frame={idx}",
                    f"--props={props_file}",
                ],
                cwd=str(ENGINE_DIR),
                check=True,
            )
            size = probe_image_size(out_png)
            rendered.append((out_png, size))
            print(f"RENDERED {out_png.name} ({size})")
    finally:
        props_file.unlink(missing_ok=True)

    print(f"DONE: {len(rendered)} slides saved to {out_dir}")


if __name__ == "__main__":
    main()

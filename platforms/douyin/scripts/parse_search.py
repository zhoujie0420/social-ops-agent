import argparse
import glob
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DOUYIN_RUNTIME = REPO_ROOT / "runtime" / "douyin"


def main():
    parser = argparse.ArgumentParser(description="Inspect raw Douyin search benchmark dumps.")
    parser.add_argument(
        "--raw-dir",
        default=str(DOUYIN_RUNTIME / "benchmarks" / "raw"),
    )
    args = parser.parse_args()
    raw_dir = args.raw_dir
    for path in sorted(glob.glob(f"{raw_dir}/search_*.json")):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        name = path.split("/")[-1]
        ok = d.get("ok")
        print(f"=== {name} | ok={ok} ===")
        if not ok:
            print("ERR:", d.get("error"))
            continue
        data = d.get("data", {})
        inner = data.get("data", data) if isinstance(data, dict) else data
        if isinstance(inner, dict):
            print("keys:", list(inner.keys()))
            items = (
                inner.get("video_list")
                or inner.get("user_list")
                or inner.get("list")
                or inner.get("data")
                or inner.get("result")
                or []
            )
        else:
            items = inner if isinstance(inner, list) else []
        print("count:", len(items))
        for i, it in enumerate(items[:10]):
            if not isinstance(it, dict):
                print(f"  [{i}] {it}")
                continue
            if i == 0:
                print("    sample_keys:", list(it.keys()))
            if "user_info" in it or ("nickname" in it and "aweme_id" not in it and "item_id" not in it and "video_id" not in it):
                u = it.get("user_info", it)
                if i == 0 and isinstance(u, dict):
                    print("    user_keys:", list(u.keys()))
                nick = u.get("nickname") or ""
                uid = u.get("unique_id") or u.get("short_id") or ""
                fans = u.get("follower_count") or 0
                fav = u.get("total_favorited") or 0
                sig = (u.get("signature") or "").replace("\n", " ")[:60]
                print(f"  [{i}] @{nick} (id={uid}) | fans={fans} fav={fav} | {sig}")
            else:
                vid = it.get("aweme_id") or it.get("item_id") or it.get("video_id") or it.get("id")
                author = it.get("author", {}) if isinstance(it.get("author"), dict) else {}
                stats = it.get("statistics", {}) if isinstance(it.get("statistics"), dict) else {}
                digg = stats.get("digg_count") or it.get("digg_count") or it.get("like_count") or 0
                comm = stats.get("comment_count") or it.get("comment_count") or 0
                coll = stats.get("collect_count") or it.get("collect_count") or 0
                share = stats.get("share_count") or it.get("share_count") or 0
                dur = it.get("duration") or (it.get("video", {}) or {}).get("duration")
                title = (it.get("desc") or it.get("title") or it.get("caption") or "").replace("\n", " ")[:90]
                nick = author.get("nickname") or it.get("author_name") or it.get("nickname") or ""
                fans = author.get("follower_count") or ""
                print(f"  [{i}] id={vid} | digg={digg} comm={comm} coll={coll} share={share} dur={dur} | @{nick}({fans}) | {title}")


if __name__ == "__main__":
    main()

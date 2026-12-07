import argparse
import json
import urllib.request
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
OUT_PATH = REPO_ROOT / "runtime" / "douyin" / "ops_state" / "today_hot_topics.json"

AI_KEYWORDS = [
    "AI", "ai", "人工智能", "大模型", "机器人", "DeepSeek", "OpenAI", "豆包", "智谱",
    "千问", "通义", "英伟达", "算力", "算法", "换脸", "造假", "肖像", "隐私", "密码",
    "裁员", "岗位", "程序员", "职场", "打工人", "副业", "手机", "智能", "自动驾驶",
    "无人机", "芯片", "科技", "马斯克", "雷军", "苹果", "华为", "字节", "腾讯", "阿里",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}


def fetch_json(url: str, timeout: int = 10):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def fetch_toutiao_hot():
    url = "https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc"
    data = fetch_json(url)
    items = []
    for idx, row in enumerate(data.get("data", []), 1):
        title = (row.get("Title") or "").strip()
        if not title:
            continue
        items.append({
            "source": "toutiao",
            "rank": idx,
            "title": title,
            "hot_value": int(row.get("HotValue") or 0),
            "label": row.get("LabelDesc") or "",
            "url": row.get("Url") or "",
        })
    return items


def fetch_baidu_hot():
    url = "https://top.baidu.com/api/board?platform=wise&tab=realtime"
    data = fetch_json(url)
    items = []
    cards = data.get("data", {}).get("cards", [])
    if cards:
        content = cards[0].get("content", [])
        for idx, row in enumerate(content, 1):
            title = (row.get("word") or row.get("query") or "").strip()
            if not title:
                continue
            items.append({
                "source": "baidu",
                "rank": idx,
                "title": title,
                "hot_value": int(row.get("hotScore") or 0),
                "label": row.get("hotTag") or "",
                "desc": (row.get("desc") or "").strip()[:120],
            })
    return items


def fetch_douyin_hot():
    url = "https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/"
    data = fetch_json(url)
    items = []
    for idx, row in enumerate(data.get("word_list", []), 1):
        title = (row.get("word") or "").strip()
        if not title:
            continue
        items.append({
            "source": "douyin",
            "rank": idx,
            "title": title,
            "hot_value": int(row.get("hot_value") or 0),
            "label": str(row.get("label") or ""),
        })
    return items


def score_topic(item: dict) -> tuple[int, list[str]]:
    title = item["title"]
    desc = item.get("desc", "")
    text = f"{title} {desc}"
    matched = [kw for kw in AI_KEYWORDS if kw.lower() in text.lower()]
    score = len(matched) * 30 + max(0, 50 - item["rank"])
    if item["source"] == "douyin":
        score += 25
    return score, matched


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Douyin, Toutiao, and Baidu hot topics.")
    parser.add_argument("--out", default=str(OUT_PATH), help="Output JSON file path.")
    args = parser.parse_args()
    out_path = Path(args.out).resolve()

    all_items = []
    errors = []
    for name, fn in [
        ("douyin", fetch_douyin_hot),
        ("toutiao", fetch_toutiao_hot),
        ("baidu", fetch_baidu_hot),
    ]:
        try:
            res = fn()
            all_items.extend(res)
            print(f"[{name}] fetched {len(res)} items")
        except Exception as e:
            errors.append({"source": name, "error": str(e)})
            print(f"[{name}] error: {e}")

    ai_related = []
    for it in all_items:
        score, matched = score_topic(it)
        if matched:
            it_copy = dict(it)
            it_copy["ai_score"] = score
            it_copy["matched_keywords"] = matched
            ai_related.append(it_copy)

    ai_related.sort(key=lambda x: (-x["ai_score"], x["rank"]))
    top_general = [it for it in all_items if it["rank"] <= 15][:25]

    payload = {
        "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total_fetched": len(all_items),
        "errors": errors,
        "ai_tech_hot_topics": ai_related[:20],
        "mass_general_top_hot": top_general,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SAVED: {out_path} (ai_tech={len(ai_related)}, general={len(top_general)})")
    print("\n--- TOP AI/TECH HOT TOPICS ---")
    for row in ai_related[:8]:
        print(f"  [{row['source']} #{row['rank']}] {row['title']} (kw={row['matched_keywords']})")
    print("\n--- TOP MASS GENERAL HOT TOPICS (can angle with AI) ---")
    for row in top_general[:8]:
        print(f"  [{row['source']} #{row['rank']}] {row['title']}")


if __name__ == "__main__":
    main()

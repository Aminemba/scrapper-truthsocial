import argparse
import subprocess
import json
import re
import html
import ast
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List


def parse_iso_dt(s: str) -> datetime:
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


def strip_html(content: str) -> str:
    if content is None:
        return ""
    content = re.sub(r"(?i)<br\s*/?>", "\n", content)
    content = re.sub(r"<[^>]+>", "", content)
    return html.unescape(content).strip()


def run_truthbrush(args: List[str]) -> str:
    p = subprocess.run(["truthbrush"] + args, capture_output=True, text=True, check=False)
    return (p.stdout or "") + "\n" + (p.stderr or "")


def parse_line_as_dict(line: str) -> Dict[str, Any] | None:
    line = line.strip()
    if not line:
        return None

    # if the line contains a dict but starts before "{", cut to "{"
    if "{" in line and not line.lstrip().startswith("{"):
        line = line[line.index("{"):]

    # Try JSON first
    if line.startswith("{") and line.endswith("}"):
        try:
            obj = json.loads(line)
            return obj if isinstance(obj, dict) else None
        except Exception:
            pass

    # Try Python dict literal (single quotes, True/False)
    if line.startswith("{") and line.endswith("}"):
        try:
            obj = ast.literal_eval(line)
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None

    return None


def parse_truthbrush_output(text: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    # 1) line-by-line dicts (JSON or Python literal)
    for raw in text.splitlines():
        d = parse_line_as_dict(raw)
        if d is not None:
            items.append(d)

    if items:
        return items

    # 2) fallback: try to parse a big JSON array/object if present
    start = None
    for i, ch in enumerate(text):
        if ch in "[{":
            start = i
            break
    if start is None:
        return []

    candidate = text[start:].strip()

    if candidate.startswith("["):
        end = candidate.rfind("]")
        if end != -1:
            candidate = candidate[: end + 1]
    elif candidate.startswith("{"):
        end = candidate.rfind("}")
        if end != -1:
            candidate = candidate[: end + 1]

    try:
        obj = json.loads(candidate)
        if isinstance(obj, list):
            return [x for x in obj if isinstance(x, dict)]
        if isinstance(obj, dict):
            return [obj]
    except Exception:
        # maybe it's python literal array/dict
        try:
            obj = ast.literal_eval(candidate)
            if isinstance(obj, list):
                return [x for x in obj if isinstance(x, dict)]
            if isinstance(obj, dict):
                return [obj]
        except Exception:
            return []

    return []


def fetch_statuses(handle: str) -> List[Dict[str, Any]]:
    out = run_truthbrush(["statuses", handle])
    return parse_truthbrush_output(out)


def fetch_comments(status_id: str, top_num: int) -> List[Dict[str, Any]]:
    out = run_truthbrush(["comments", status_id, "--includeall", "--onlyfirst", str(top_num)])
    return parse_truthbrush_output(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--handle", required=True)
    ap.add_argument("--days", type=int, default=2)
    ap.add_argument("--max-comments", type=int, default=5000)
    ap.add_argument("--out", default="posts_last2days_with_comments.json")
    args = ap.parse_args()

    now_utc = datetime.now(timezone.utc)
    cutoff = now_utc - timedelta(days=args.days)

    statuses = fetch_statuses(args.handle)

    selected = []
    for st in statuses:
        created_at = st.get("created_at")
        if not created_at:
            continue
        try:
            dt = parse_iso_dt(created_at)
        except Exception:
            continue
        if dt >= cutoff:
            selected.append(st)

    selected.sort(key=lambda x: parse_iso_dt(x["created_at"]), reverse=True)

    export_posts = []
    for st in selected:
        sid = st.get("id")
        if not sid:
            continue

        comments = fetch_comments(sid, args.max_comments)

        post_obj = {
            "id": sid,
            "created_at": st.get("created_at"),
            "url": st.get("url"),
            "replies_count": st.get("replies_count"),
            "reblogs_count": st.get("reblogs_count"),
            "favourites_count": st.get("favourites_count"),
            "content_text": strip_html(st.get("content", "")),
            "comments_count_fetched": len(comments),
            "comments": [],
        }

        for c in comments:
            acc = c.get("account") or {}
            post_obj["comments"].append({
                "id": c.get("id"),
                "created_at": c.get("created_at"),
                "url": c.get("url"),
                "author_username": acc.get("username"),
                "author_display_name": acc.get("display_name"),
                "content_text": strip_html(c.get("content", "")),
            })

        export_posts.append(post_obj)

    result = {
        "handle": args.handle,
        "generated_at_utc": now_utc.isoformat(),
        "cutoff_utc": cutoff.isoformat(),
        "posts_count": len(export_posts),
        "posts": export_posts,
    }

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"OK ✅ Export terminé: {args.out} | posts={len(export_posts)}")


if __name__ == "__main__":
    main()

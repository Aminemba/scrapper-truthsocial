import argparse
import subprocess
import json
import re
import html
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Iterable, Optional


def parse_iso_dt(s: str) -> datetime:
    # ex: "2026-01-16T22:59:04.126Z"
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


def strip_html(content: str) -> str:
    if content is None:
        return ""
    # convert <br> to newline
    content = re.sub(r"(?i)<br\s*/?>", "\n", content)
    # remove all tags
    content = re.sub(r"<[^>]+>", "", content)
    # unescape &amp; etc
    content = html.unescape(content)
    return content.strip()


def iter_json_lines(text: str) -> Iterable[Dict[str, Any]]:
    """
    truthbrush prints logs + JSON objects.
    We keep only lines that look like JSON objects.
    """
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{") or not line.endswith("}"):
            continue
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def run_truthbrush(args: List[str]) -> str:
    """
    Run truthbrush and return combined stdout+stderr (because logs can be in either).
    """
    p = subprocess.run(
        ["truthbrush"] + args,
        capture_output=True,
        text=True,
        check=False,
    )
    return (p.stdout or "") + "\n" + (p.stderr or "")


def fetch_statuses(handle: str) -> List[Dict[str, Any]]:
    # CLI: truthbrush statuses HANDLE :contentReference[oaicite:2]{index=2}
    out = run_truthbrush(["statuses", handle])
    return list(iter_json_lines(out))


def fetch_comments(status_id: str, top_num: int) -> List[Dict[str, Any]]:
    # CLI: truthbrush comments POST --includeall --onlyfirst TOP_NUM :contentReference[oaicite:3]{index=3}
    out = run_truthbrush(["comments", status_id, "--includeall", "--onlyfirst", str(top_num)])
    return list(iter_json_lines(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--handle", required=True, help="Truth Social handle (sans @)")
    ap.add_argument("--days", type=int, default=2, help="Nombre de jours à remonter (défaut=2)")
    ap.add_argument("--max-comments", type=int, default=2000, help="Nombre max de commentaires à récupérer par post")
    ap.add_argument("--out", default="posts_last2days_with_comments.json", help="Fichier de sortie JSON")
    args = ap.parse_args()

    now_utc = datetime.now(timezone.utc)
    cutoff = now_utc - timedelta(days=args.days)

    statuses = fetch_statuses(args.handle)

    # Filtrer sur created_at >= cutoff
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

    # Trier du plus récent au plus ancien
    selected.sort(key=lambda x: parse_iso_dt(x["created_at"]), reverse=True)

    export_posts = []
    for st in selected:
        sid = st.get("id")
        if not sid:
            continue

        post_obj = {
            "id": sid,
            "created_at": st.get("created_at"),
            "url": st.get("url"),
            "language": st.get("language"),
            "visibility": st.get("visibility"),
            "replies_count": st.get("replies_count"),
            "reblogs_count": st.get("reblogs_count"),
            "favourites_count": st.get("favourites_count"),
            "content_text": strip_html(st.get("content", "")),
            "comments": [],
        }

        comments = fetch_comments(sid, args.max_comments)
        for c in comments:
            acc = c.get("account") or {}
            post_obj["comments"].append({
                "id": c.get("id"),
                "created_at": c.get("created_at"),
                "url": c.get("url"),
                "author_username": acc.get("username"),
                "author_display_name": acc.get("display_name"),
                "author_url": acc.get("url"),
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

    print(f"OK ✅ Export terminé: {args.out} (posts={len(export_posts)})")


if __name__ == "__main__":
    main()

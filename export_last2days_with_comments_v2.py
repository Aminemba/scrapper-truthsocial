import argparse
import json
import os
import re
import html
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import requests


BASE_URL = "https://truthsocial.com"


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


def auth_headers(token: str) -> Dict[str, str]:
    # Mastodon-style token
    return {"Authorization": f"Bearer {token}"}


def get_json(url: str, token: str, params: Optional[Dict[str, Any]] = None) -> Any:
    r = requests.get(url, headers=auth_headers(token), params=params, timeout=60)
    r.raise_for_status()
    return r.json()


def fetch_statuses(handle: str, token: str, limit: int = 40) -> List[Dict[str, Any]]:
    # Fetch user by handle
    account = get_json(f"{BASE_URL}/api/v1/accounts/lookup", token, params={"acct": handle})
    account_id = account["id"]

    # Get recent statuses
    statuses = get_json(f"{BASE_URL}/api/v1/accounts/{account_id}/statuses", token, params={"limit": limit})
    return statuses


def fetch_context(status_id: str, token: str) -> Dict[str, Any]:
    # Returns {"ancestors": [...], "descendants": [...]}
    return get_json(f"{BASE_URL}/api/v1/statuses/{status_id}/context", token)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--handle", required=True)
    ap.add_argument("--days", type=int, default=2)
    ap.add_argument("--out", default="posts_2days_with_comments.json")
    ap.add_argument("--token", default=os.getenv("TRUTHSOCIAL_TOKEN", ""), help="Bearer token (or env TRUTHSOCIAL_TOKEN)")
    ap.add_argument("--max-statuses", type=int, default=50, help="How many recent statuses to load before filtering")
    args = ap.parse_args()

    if not args.token:
        raise SystemExit(
            "❌ Token manquant. Mets-le dans env TRUTHSOCIAL_TOKEN ou passe --token <...>."
        )

    now_utc = datetime.now(timezone.utc)
    cutoff = now_utc - timedelta(days=args.days)

    statuses = fetch_statuses(args.handle, args.token, limit=args.max_statuses)

    # Filter last N days
    selected = []
    for st in statuses:
        created_at = st.get("created_at")
        if not created_at:
            continue
        dt = parse_iso_dt(created_at)
        if dt >= cutoff:
            selected.append(st)

    # newest first
    selected.sort(key=lambda x: parse_iso_dt(x["created_at"]), reverse=True)

    export_posts = []
    for st in selected:
        sid = st["id"]
        ctx = fetch_context(sid, args.token)
        descendants = ctx.get("descendants", []) or []

        post_obj = {
            "id": sid,
            "created_at": st.get("created_at"),
            "url": st.get("url"),
            "replies_count": st.get("replies_count"),
            "reblogs_count": st.get("reblogs_count"),
            "favourites_count": st.get("favourites_count"),
            "content_text": strip_html(st.get("content", "")),
            "comments_count_fetched": len(descendants),
            "comments": [],
        }

        for c in descendants:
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

    print(f"OK ✅ Export: {args.out} | posts={len(export_posts)}")


if __name__ == "__main__":
    main()

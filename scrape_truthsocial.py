import json
import os
import re
import subprocess
import time
from html import unescape
from pathlib import Path
from typing import Any, Dict, List, Optional


# ----------------------------
# CONFIG
# ----------------------------
OUT_DIR = Path("out")
OUT_DIR.mkdir(exist_ok=True)

HANDLE = "realDonaldTrump"      # <-- username (pas l'id)
SLEEP_SECONDS = 1.5
COMMENTS_TOP_NUM = 500

POSTS_JSONL = OUT_DIR / f"{HANDLE}_posts.jsonl"
POSTS_CSV = OUT_DIR / f"{HANDLE}_posts.csv"


# ----------------------------
# CLI RUNNER
# ----------------------------
def run_truthbrush(args: List[str]) -> str:
    cmd = ["truthbrush"] + args
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        # Ne pas planter silencieusement : on renvoie stderr + stdout
        raise RuntimeError(
            f"Command failed: {' '.join(cmd)}\n"
            f"STDERR:\n{p.stderr}\n"
            f"STDOUT:\n{p.stdout}"
        )
    return (p.stdout or "").strip()


# ----------------------------
# PARSERS
# ----------------------------
def strip_html(html_text: str) -> str:
    if not html_text:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", html_text, flags=re.IGNORECASE)
    text = re.sub(r"</p\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<.*?>", "", text)
    return unescape(text).strip()


def safe_get(d: Dict[str, Any], key: str, default=None):
    return d.get(key, default)


def extract_counts(status: Dict[str, Any]) -> Dict[str, Optional[int]]:
    return {
        "likes_count": safe_get(status, "favourites_count", safe_get(status, "favorites_count")),
        "retruth_count": safe_get(status, "reblogs_count", safe_get(status, "reblog_count")),
        "replies_count": safe_get(status, "replies_count", safe_get(status, "reply_count")),
    }


def parse_json_objects_per_line(raw: str) -> List[Dict[str, Any]]:
    """
    truthbrush statuses renvoie souvent 1 objet JSON par ligne.
    """
    items: List[Dict[str, Any]] = []
    for line in (raw or "").splitlines():
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return items


def parse_first_json_block(raw: str) -> Any:
    """
    Extract first complete JSON block ([...] or {...}) from text.
    """
    s = (raw or "").strip()

    start = s.find("[")
    if start != -1:
        level = 0
        for i in range(start, len(s)):
            if s[i] == "[":
                level += 1
            elif s[i] == "]":
                level -= 1
                if level == 0:
                    return json.loads(s[start:i + 1])

    start = s.find("{")
    if start != -1:
        level = 0
        for i in range(start, len(s)):
            if s[i] == "{":
                level += 1
            elif s[i] == "}":
                level -= 1
                if level == 0:
                    return json.loads(s[start:i + 1])

    raise ValueError("No JSON block found.")


# ----------------------------
# FETCHERS
# ----------------------------
def fetch_latest_statuses(username: str) -> List[Dict[str, Any]]:
    """
    Récupère le dernier lot de posts.
    IMPORTANT: ici truthbrush attend le username.
    """
    raw = run_truthbrush(["statuses", username])

    # cas 1: JSON par ligne
    posts = parse_json_objects_per_line(raw)
    if posts:
        return posts

    # cas 2: liste JSON
    try:
        data = parse_first_json_block(raw)
        if isinstance(data, list):
            return data
    except Exception:
        pass

    return []


def fetch_comments_for_post(post_id: str, top_num: int) -> List[Dict[str, Any]]:
    """
    Récupère les commentaires. Peut renvoyer une liste JSON ou JSON par ligne.
    """
    # Essai 1
    try:
        raw = run_truthbrush(["comments", post_id, "--includeall", str(top_num)])
        comments = parse_json_objects_per_line(raw)
        if comments:
            return comments
        data = parse_first_json_block(raw)
        return data if isinstance(data, list) else []
    except Exception:
        pass

    # Fallback
    try:
        raw = run_truthbrush(["comments", post_id, "--includeall", "--onlyfirst", str(top_num)])
        comments = parse_json_objects_per_line(raw)
        if comments:
            return comments
        data = parse_first_json_block(raw)
        return data if isinstance(data, list) else []
    except Exception:
        return []


# ----------------------------
# OUTPUT
# ----------------------------
def append_jsonl(path: Path, obj: Dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def write_csv_summary(path: Path, rows: List[Dict[str, Any]]) -> None:
    import csv
    fields = ["id", "created_at", "text", "likes_count", "retruth_count", "replies_count", "comments_count", "url"]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})


# ----------------------------
# MAIN
# ----------------------------
def main():
    print("SCRIPT STARTED")
    print(f"Working dir: {os.getcwd()}")
    print(f"Output dir:  {OUT_DIR.resolve()}")

    print(f"\n➡️ Fetch latest statuses for @{HANDLE} ...")

    try:
        statuses = fetch_latest_statuses(HANDLE)
    except RuntimeError as e:
        # On affiche l’erreur complète (utile)
        print("\n❌ truthbrush statuses a échoué :")
        print(str(e))
        print("\n👉 Fix: utilise le username (ex: realDonaldTrump) et pas l'id; et assure-toi que lookup marche.")
        return

    print(f"✅ {len(statuses)} posts récupérés\n")

    summary_rows: List[Dict[str, Any]] = []

    for i, st in enumerate(statuses, 1):
        post_id = str(st.get("id"))
        created_at = st.get("created_at")
        content_html = st.get("content", "")
        text = strip_html(content_html)
        url = st.get("url") or st.get("uri")

        counts = extract_counts(st)

        print(f"[{i}/{len(statuses)}] Post {post_id} | {created_at}")

        comments: List[Dict[str, Any]] = []
        try:
            comments = fetch_comments_for_post(post_id, COMMENTS_TOP_NUM)
            print(f"  ↳ comments: {len(comments)}")
        except Exception as e:
            print(f"  ⚠️ comments failed for {post_id}: {e}")

        record = {
            "id": post_id,
            "created_at": created_at,
            "text": text,
            "url": url,
            **counts,
            "comments": [
                {
                    "id": c.get("id"),
                    "created_at": c.get("created_at"),
                    "author": (c.get("account") or {}).get("acct"),
                    "text": strip_html(c.get("content", "")),
                    "url": c.get("url") or c.get("uri"),
                }
                for c in (comments or [])
            ],
        }

        append_jsonl(POSTS_JSONL, record)

        summary_rows.append({
            "id": post_id,
            "created_at": created_at,
            "text": text[:5000],
            "likes_count": counts["likes_count"],
            "retruth_count": counts["retruth_count"],
            "replies_count": counts["replies_count"],
            "comments_count": len(record["comments"]),
            "url": url,
        })

        time.sleep(SLEEP_SECONDS)

    write_csv_summary(POSTS_CSV, summary_rows)

    print(f"\n✅ JSONL écrit: {POSTS_JSONL.resolve()}")
    print(f"✅ CSV résumé écrit: {POSTS_CSV.resolve()}")
    print("DONE")


if __name__ == "__main__":
    main()

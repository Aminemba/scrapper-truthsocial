import csv
import json
import os
import re
import subprocess
import time
from html import unescape
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# ============================================================
# CONFIG
# ============================================================
HANDLE = "@realDonaldTrump"

OUT_DIR = Path("output")
OUT_DIR.mkdir(exist_ok=True)

POSTS_JSONL = OUT_DIR / f"{HANDLE}_posts_with_comments.jsonl"
POSTS_CSV = OUT_DIR / f"{HANDLE}_posts_summary.csv"

# Pour éviter les rate limits
SLEEP_BETWEEN_POSTS = 6.0

# Commentaires
COMMENTS_TOP_NUM = 10          # commence petit (10). Tu peux augmenter après.
COMMENTS_RETRIES = 5           # nombre de retries si 429
BACKOFF_BASE_SECONDS = 30      # 30s, puis 60s, puis 90s...


# ============================================================
# Helpers
# ============================================================
def strip_html(html_text: str) -> str:
    """Convertit le contenu HTML de Truth Social en texte lisible."""
    if not html_text:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", html_text, flags=re.IGNORECASE)
    text = re.sub(r"</p\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<.*?>", "", text)
    return unescape(text).strip()


def parse_json_objects_per_line(raw: str) -> List[Dict[str, Any]]:
    """Truthbrush renvoie souvent 1 JSON par ligne."""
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
    Fallback si la sortie n'est pas en json-per-line.
    On tente de récupérer le 1er bloc JSON (list ou object).
    """
    s = (raw or "").strip()

    # liste [...]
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

    # objet {...}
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


def extract_counts(status: Dict[str, Any]) -> Dict[str, Optional[int]]:
    """Normalise les champs compteurs."""
    return {
        "likes_count": status.get("favourites_count", status.get("favorites_count")),
        "retruth_count": status.get("reblogs_count", status.get("reblog_count")),
        "replies_count": status.get("replies_count", status.get("reply_count")),
    }


def append_jsonl(path: Path, obj: Dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def write_csv_summary(path: Path, rows: List[Dict[str, Any]]) -> None:
    fields = [
        "id", "created_at", "text",
        "likes_count", "retruth_count", "replies_count",
        "comments_count", "url", "comments_status"
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})


def is_429(err: Exception) -> bool:
    s = str(err)
    return ("HTTP Error 429" in s) or (" 429" in s) or ("status_code=429" in s)


# ============================================================
# Truthbrush runner
# ============================================================
def run_truthbrush(args: List[str], extra_env: Optional[Dict[str, str]] = None) -> str:
    """
    Exécute truthbrush avec un env contrôlé.
    extra_env permet d'injecter/override des variables ENV seulement pour cet appel.
    """
    cmd = ["truthbrush"] + args
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)

    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if p.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(cmd)}\n"
            f"STDERR:\n{p.stderr}\n"
            f"STDOUT:\n{p.stdout}"
        )
    return (p.stdout or "").strip()


# ============================================================
# Fetchers
# ============================================================
def fetch_latest_statuses(username: str) -> List[Dict[str, Any]]:
    """
    IMPORTANT : on force cet appel à NE PAS faire login.
    On vide USER/PASS uniquement pour cette commande.
    """
    raw = run_truthbrush(
        ["statuses", username],
        extra_env={
            "TRUTHSOCIAL_USERNAME": "",
            "TRUTHSOCIAL_PASSWORD": "",
        },
    )

    posts = parse_json_objects_per_line(raw)
    if posts:
        return posts

    try:
        data = parse_first_json_block(raw)
        if isinstance(data, list):
            return data
    except Exception:
        pass

    return []


def fetch_comments(post_id: str, top_num: int, username: str, password: str) -> Tuple[List[Dict[str, Any]], str]:
    """
    Récupère les commentaires via truthbrush comments.
    Si 429, backoff + retry automatique.
    """
    if not username or not password:
        return [], "skipped(no-credentials)"

    for attempt in range(1, COMMENTS_RETRIES + 1):
        try:
            raw = run_truthbrush(
                ["comments", post_id, "--includeall", str(top_num)],
                extra_env={
                    "TRUTHSOCIAL_USERNAME": username,
                    "TRUTHSOCIAL_PASSWORD": password,
                },
            )

            items = parse_json_objects_per_line(raw)
            if items:
                return items, "ok(line-json)"

            try:
                data = parse_first_json_block(raw)
                if isinstance(data, list):
                    return data, "ok(list-json)"
            except Exception:
                pass

            return [], "empty-or-unparsed"

        except Exception as e:
            if is_429(e):
                wait_s = BACKOFF_BASE_SECONDS * attempt
                print(f"  ⏳ 429 sur comments. Attente {wait_s}s puis retry ({attempt}/{COMMENTS_RETRIES})...")
                time.sleep(wait_s)
                continue

            return [], f"error: {e}"

    return [], "rate-limited-exhausted"


# ============================================================
# MAIN
# ============================================================
def main() -> None:
    print("SCRIPT STARTED")
    print(f"Working dir: {os.getcwd()}")
    print(f"Output dir:  {OUT_DIR.resolve()}")

    # Credentials pour comments (si tu veux)
    user = os.getenv("TRUTHSOCIAL_USERNAME", "")
    pwd = os.getenv("TRUTHSOCIAL_PASSWORD", "")

    # Reset output files
    if POSTS_JSONL.exists():
        POSTS_JSONL.unlink()
    if POSTS_CSV.exists():
        POSTS_CSV.unlink()

    print(f"\n➡️ Fetch latest statuses for @{HANDLE} ...")
    statuses = fetch_latest_statuses(HANDLE)
    print(f"✅ {len(statuses)} posts récupérés\n")

    summary_rows: List[Dict[str, Any]] = []

    for i, st in enumerate(statuses, 1):
        post_id = str(st.get("id", ""))
        created_at = st.get("created_at")
        text = strip_html(st.get("content", ""))
        url = st.get("url") or st.get("uri")

        counts = extract_counts(st)

        print(f"[{i}/{len(statuses)}] Post {post_id} | {created_at}")

        comments, comments_status = fetch_comments(post_id, COMMENTS_TOP_NUM, user, pwd)
        print(f"  ↳ comments: {len(comments)} ({comments_status})")

        record = {
            "id": post_id,
            "created_at": created_at,
            "text": text,
            "url": url,
            "likes_count": counts["likes_count"],
            "retruth_count": counts["retruth_count"],
            "replies_count": counts["replies_count"],
            "comments_status": comments_status,
            "comments": [
                {
                    "id": c.get("id"),
                    "created_at": c.get("created_at"),
                    "author": (c.get("account") or {}).get("acct"),
                    "text": strip_html(c.get("content", "")),
                    "url": c.get("url") or c.get("uri"),
                    "likes_count": c.get("favourites_count", c.get("favorites_count")),
                    "retruth_count": c.get("reblogs_count", c.get("reblog_count")),
                    "replies_count": c.get("replies_count", c.get("reply_count")),
                }
                for c in comments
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
            "comments_status": comments_status,
        })

        time.sleep(SLEEP_BETWEEN_POSTS)

    write_csv_summary(POSTS_CSV, summary_rows)

    print(f"\n✅ JSONL écrit: {POSTS_JSONL.resolve()}")
    print(f"✅ CSV résumé écrit: {POSTS_CSV.resolve()}")
    print("DONE")


if __name__ == "__main__":
    main()

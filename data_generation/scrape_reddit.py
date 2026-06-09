"""
Phase 3 Step 1 — Reddit Data Collection
Uses Arctic Shift (free Reddit archive, no auth needed)
to download health-related posts from relevant subreddits.

Output: data/raw/reddit_raw.jsonl
"""

import json
import time
import requests
from pathlib import Path
from datetime import datetime

BASE       = Path(__file__).parent.parent
OUTPUT     = BASE / "data" / "raw" / "reddit_raw.jsonl"

# ── Subreddits to scrape ───────────────────────────────────────────────────────
# Chosen because they contain therapeutic claims, supplement discussions,
# alternative medicine advice — exactly what CAMCRA targets
SUBREDDITS = [
    # Metabolic
    "diabetes", "diabetes_t2", "diabetes_t1", "prediabetes",
    "thyroid", "Hashimotos",
    # Supplements / alternative
    "supplements", "herbalism", "alternativehealth",
    "naturalremedies", "ChineseMedicine",
    # Conditions
    "cancer", "breastcancer", "ChronicPain", "Fibromyalgia",
    "migraine", "Epilepsy", "MultipleSclerosis",
    "PCOS", "endometriosis", "menopause",
    "Eczema", "Psoriasis", "acne",
    "hypertension", "HeartDisease",
    "ibs", "CrohnsDisease", "GERD",
    "anxiety", "depression", "ADHD",
    "Hypothyroidism", "Hyperthyroidism",
    "arthritis", "osteoporosis",
    "sleep", "insomnia",
    "lupus", "AutoimmuneDisease",
    "nutrition", "EatHealthy",
]

# ── Arctic Shift API ───────────────────────────────────────────────────────────
# Free, no auth, community-maintained Reddit archive
BASE_URL = "https://arctic-shift.photon-reddit.com/api/posts/search"

POSTS_PER_SUB   = 500   # per subreddit
REQUEST_DELAY   = 1.5   # seconds between requests (be a good citizen)
BATCH_SIZE      = 100   # max per API call

# ── Keyword filters — must contain health claim language ──────────────────────
HEALTH_KEYWORDS = [
    # Interventions
    "supplement", "herb", "remedy", "medicine", "medication", "pill",
    "vitamin", "mineral", "oil", "extract", "tea", "tincture",
    "diet", "fasting", "keto", "paleo", "vegan",
    "cannabis", "cbd", "thc", "marijuana",
    "acupuncture", "homeopathic", "homeopathy", "naturopath",
    "essential oil", "colloidal silver", "turmeric", "cinnamon",
    "berberine", "metformin", "insulin", "statin",
    # Outcome language
    "cured", "healed", "helped", "works", "worked", "fixed",
    "reversed", "eliminated", "reduced", "improved",
    "instead of", "replaced", "stopped taking", "quit my",
    "off my medication", "no longer need",
    # Claim framing
    "doctor doesn't", "big pharma", "natural cure",
    "they don't want you", "ancient remedy",
]

def has_health_content(text):
    """Returns True if post contains health claim language."""
    text_lower = text.lower()
    return any(kw in text_lower for kw in HEALTH_KEYWORDS)

def fetch_subreddit(subreddit, limit):
    """
    Fetch posts from a subreddit via Arctic Shift API.
    Returns list of raw post dicts.
    """
    posts = []
    after = "2019-01-01"   # start date
    before = "2023-06-01"  # before Reddit killed Pushshift

    while len(posts) < limit:
        params = {
            "subreddit": subreddit,
            "limit":     min(BATCH_SIZE, limit - len(posts)),
            "after":     after,
            "before":    before,
            "sort":      "desc",
        }

        try:
            resp = requests.get(BASE_URL, params=params, timeout=15)
            if resp.status_code != 200:
                print(f"    HTTP {resp.status_code} for r/{subreddit} — skipping")
                break

            data = resp.json()
            batch = data.get("data", [])

            if not batch:
                break  # no more posts

            posts.extend(batch)

            # Move window back using oldest post's timestamp
            oldest = min(p.get("created_utc", 0) for p in batch)
            before = datetime.utcfromtimestamp(oldest).strftime("%Y-%m-%d")

            time.sleep(REQUEST_DELAY)

        except requests.exceptions.RequestException as e:
            print(f"    Request error for r/{subreddit}: {e}")
            time.sleep(5)
            break

    return posts


def clean_post(post, subreddit):
    """Extract and clean relevant fields from a raw post."""
    # Combine title + selftext for richer content
    title    = post.get("title", "") or ""
    selftext = post.get("selftext", "") or ""

    # Skip deleted/removed/empty
    if selftext in ["[deleted]", "[removed]", ""]:
        text = title
    else:
        text = f"{title}. {selftext}" if title else selftext

    text = text.strip()

    return {
        "reddit_id":   post.get("id", ""),
        "subreddit":   subreddit,
        "text":        text,
        "score":       post.get("score", 0),
        "created_utc": post.get("created_utc", 0),
        "url":         f"https://reddit.com{post.get('permalink', '')}",
    }


def main():
    print("=" * 55)
    print("  Phase 3 Step 1 — Reddit Data Collection")
    print("  Source: Arctic Shift (free Reddit archive)")
    print("=" * 55)

    # Load already-scraped IDs to avoid duplicates on resume
    existing_ids = set()
    if OUTPUT.exists():
        with open(OUTPUT) as f:
            for line in f:
                try:
                    existing_ids.add(json.loads(line)["reddit_id"])
                except:
                    pass
        print(f"\nResuming: {len(existing_ids)} posts already collected")

    total_collected = len(existing_ids)
    total_filtered  = 0

    with open(OUTPUT, "a") as out:
        for sub in SUBREDDITS:
            print(f"\n  Fetching r/{sub}...")

            posts = fetch_subreddit(sub, POSTS_PER_SUB)
            sub_count = 0

            for post in posts:
                cleaned = clean_post(post, sub)

                # Skip if already collected
                if cleaned["reddit_id"] in existing_ids:
                    continue

                # Skip if too short
                if len(cleaned["text"]) < 50:
                    continue

                # Skip if no health content
                if not has_health_content(cleaned["text"]):
                    total_filtered += 1
                    continue

                out.write(json.dumps(cleaned) + "\n")
                out.flush()
                existing_ids.add(cleaned["reddit_id"])
                sub_count += 1
                total_collected += 1

            print(f"    Kept {sub_count} posts from r/{sub} "
                  f"(total: {total_collected})")

    print(f"\n{'='*55}")
    print(f"  Scraping complete")
    print(f"  Total posts collected:  {total_collected}")
    print(f"  Posts filtered (no health content): {total_filtered}")
    print(f"  Output: {OUTPUT}")
    print(f"\n  Next: run label_reddit.py")
    print(f"{'='*55}")


if __name__ == "__main__":
    main()
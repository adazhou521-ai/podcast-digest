#!/usr/bin/env python3
"""Fetch latest episodes from a podcast RSS feed."""

import sys
import json
import yaml
import re
import ssl
import urllib.request
from pathlib import Path
from datetime import datetime

try:
    import feedparser
except ImportError:
    print(json.dumps({"error": "feedparser not installed. Run: pip install feedparser"}))
    sys.exit(1)


CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"


def load_config():
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def find_podcast(query: str, config: dict) -> tuple[str, dict] | None:
    """Find podcast by key or name (fuzzy match)."""
    query_lower = query.lower().strip()
    podcasts = config.get("podcasts", {})

    # Exact key match
    if query_lower in podcasts:
        return query_lower, podcasts[query_lower]

    # Fuzzy name match
    for key, info in podcasts.items():
        name = info.get("name", "").lower()
        if query_lower in name or query_lower in key:
            return key, info

    # Try matching individual words
    for key, info in podcasts.items():
        name = info.get("name", "").lower()
        if any(word in name or word in key for word in query_lower.split()):
            return key, info

    return None


def extract_youtube_id(description: str) -> str | None:
    """Try to extract YouTube video ID from episode description."""
    patterns = [
        r'youtu\.be/([a-zA-Z0-9_-]{11})',
        r'youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})',
        r'youtube\.com/embed/([a-zA-Z0-9_-]{11})',
    ]
    for pattern in patterns:
        match = re.search(pattern, description or "")
        if match:
            return match.group(1)
    return None


def fetch_latest(podcast_query: str, count: int = 1):
    config = load_config()
    result = find_podcast(podcast_query, config)

    if not result:
        available = list(config.get("podcasts", {}).keys())
        return {
            "error": f"Podcast '{podcast_query}' not found.",
            "available": available,
            "hint": "Add it to config.yaml or use one of the available names."
        }

    key, podcast_info = result
    rss_url = podcast_info.get("rss")
    youtube_channel = podcast_info.get("youtube_channel", "")

    if not rss_url:
        return {"error": f"No RSS URL configured for '{key}'."}

    # Handle SSL certificate issues on macOS
    try:
        import certifi
        ssl_context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

    try:
        req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
        response = urllib.request.urlopen(req, context=ssl_context)
        feed_content = response.read()
        feed = feedparser.parse(feed_content)
    except Exception:
        # Fallback: try feedparser directly
        feed = feedparser.parse(rss_url)

    if feed.bozo and not feed.entries:
        return {"error": f"Failed to parse RSS feed: {feed.bozo_exception}"}

    episodes = []
    for entry in feed.entries[:count]:
        # Get audio URL from enclosure
        audio_url = None
        for link in entry.get("links", []):
            if link.get("type", "").startswith("audio/") or link.get("rel") == "enclosure":
                audio_url = link.get("href")
                break
        if not audio_url:
            enclosures = entry.get("enclosures", [])
            if enclosures:
                audio_url = enclosures[0].get("href")

        # Parse date
        published = entry.get("published", entry.get("updated", ""))
        pub_date = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            pub_date = datetime(*entry.published_parsed[:6]).isoformat()

        # Try to find YouTube link
        description = entry.get("summary", "") + " " + entry.get("content", [{}])[0].get("value", "") if entry.get("content") else entry.get("summary", "")
        yt_id = extract_youtube_id(description)
        youtube_url = f"https://www.youtube.com/watch?v={yt_id}" if yt_id else None

        # Extract episode number if present
        title = entry.get("title", "Unknown")
        ep_num = None
        ep_match = re.search(r'#(\d+)', title)
        if ep_match:
            ep_num = int(ep_match.group(1))

        episodes.append({
            "title": title,
            "episode_number": ep_num,
            "published": pub_date or published,
            "description": (entry.get("summary", "") or "")[:500],
            "audio_url": audio_url,
            "youtube_url": youtube_url,
            "youtube_channel": youtube_channel,
            "link": entry.get("link", ""),
            "duration": entry.get("itunes_duration", ""),
        })

    return {
        "podcast": podcast_info.get("name", key),
        "podcast_key": key,
        "episode_count": len(episodes),
        "episodes": episodes,
    }


def list_podcasts():
    config = load_config()
    podcasts = config.get("podcasts", {})
    result = []
    for key, info in podcasts.items():
        result.append({
            "key": key,
            "name": info.get("name", key),
            "rss": info.get("rss", ""),
            "youtube_channel": info.get("youtube_channel", ""),
        })
    return {"podcasts": result, "count": len(result)}


def add_podcast(name: str, key: str, rss_url: str, youtube_channel: str = ""):
    config = load_config()
    if "podcasts" not in config:
        config["podcasts"] = {}

    config["podcasts"][key] = {
        "name": name,
        "rss": rss_url,
    }
    if youtube_channel:
        config["podcasts"][key]["youtube_channel"] = youtube_channel

    with open(CONFIG_PATH, "w") as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

    return {"success": True, "message": f"Added podcast '{name}' with key '{key}'."}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: fetch_latest.py <command> [args]"}))
        sys.exit(1)

    command = sys.argv[1]

    if command == "fetch":
        query = sys.argv[2] if len(sys.argv) > 2 else ""
        count = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        print(json.dumps(fetch_latest(query, count), ensure_ascii=False, indent=2))

    elif command == "list":
        print(json.dumps(list_podcasts(), ensure_ascii=False, indent=2))

    elif command == "add":
        if len(sys.argv) < 5:
            print(json.dumps({"error": "Usage: fetch_latest.py add <name> <key> <rss_url> [youtube_channel]"}))
            sys.exit(1)
        name = sys.argv[2]
        key = sys.argv[3]
        rss_url = sys.argv[4]
        yt = sys.argv[5] if len(sys.argv) > 5 else ""
        print(json.dumps(add_podcast(name, key, rss_url, yt), ensure_ascii=False, indent=2))

    else:
        print(json.dumps({"error": f"Unknown command: {command}"}))

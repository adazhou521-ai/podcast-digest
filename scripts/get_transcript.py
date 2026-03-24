#!/usr/bin/env python3
"""Get transcript for a podcast episode using multiple strategies."""

import sys
import json
import subprocess
import tempfile
import re
import os
from pathlib import Path


CACHE_DIR = Path(__file__).parent.parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)


def get_youtube_transcript(youtube_url: str) -> dict:
    """Strategy 1: Get YouTube auto-captions via yt-dlp (fastest, free)."""
    try:
        # Check if yt-dlp is available
        subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {"error": "yt-dlp not installed. Run: brew install yt-dlp"}

    # Extract video ID for caching
    vid_match = re.search(r'(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})', youtube_url)
    vid_id = vid_match.group(1) if vid_match else "unknown"
    cache_file = CACHE_DIR / f"{vid_id}.txt"

    if cache_file.exists():
        return {
            "source": "youtube_cached",
            "transcript": cache_file.read_text(),
            "video_id": vid_id,
        }

    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = os.path.join(tmpdir, "subs")

        # Try to get subtitles (auto-generated or manual)
        cmd = [
            "yt-dlp",
            "--write-auto-sub",
            "--write-sub",
            "--sub-lang", "en",
            "--sub-format", "vtt",
            "--skip-download",
            "-o", output_path,
            youtube_url,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        # Find the subtitle file
        sub_file = None
        for ext in [".en.vtt", ".en.auto.vtt"]:
            candidate = Path(output_path + ext)
            if candidate.exists():
                sub_file = candidate
                break

        # Also check for any .vtt file in tmpdir
        if not sub_file:
            vtt_files = list(Path(tmpdir).glob("*.vtt"))
            if vtt_files:
                sub_file = vtt_files[0]

        if not sub_file:
            return {
                "error": "No subtitles found for this video.",
                "stderr": result.stderr[-500:] if result.stderr else "",
            }

        # Parse VTT to plain text with timestamps
        raw_vtt = sub_file.read_text()
        transcript = parse_vtt(raw_vtt)

        # Cache it
        cache_file.write_text(transcript)

        return {
            "source": "youtube",
            "transcript": transcript,
            "video_id": vid_id,
            "char_count": len(transcript),
        }


def parse_vtt(vtt_content: str) -> str:
    """Parse VTT subtitle file to clean text with timestamps."""
    lines = vtt_content.split("\n")
    result = []
    current_time = None
    seen_text = set()
    timestamp_pattern = re.compile(r'(\d{2}):(\d{2}):(\d{2})\.\d{3}\s*-->')

    for line in lines:
        line = line.strip()

        # Skip VTT header and empty lines
        if not line or line.startswith("WEBVTT") or line.startswith("Kind:") or line.startswith("Language:"):
            continue

        # Check for timestamp line
        ts_match = timestamp_pattern.match(line)
        if ts_match:
            h, m, s = int(ts_match.group(1)), int(ts_match.group(2)), int(ts_match.group(3))
            current_time = f"{h:02d}:{m:02d}:{s:02d}"
            continue

        # Skip numeric cue identifiers
        if line.isdigit():
            continue

        # Clean HTML tags
        clean = re.sub(r'<[^>]+>', '', line)
        clean = clean.strip()

        if not clean or clean in seen_text:
            continue

        seen_text.add(clean)

        # Add timestamp every ~60 seconds worth of text
        if current_time and len(result) % 15 == 0:
            result.append(f"\n[{current_time}]")

        result.append(clean)

    return " ".join(result)


def search_youtube_for_episode(podcast_name: str, episode_title: str) -> str | None:
    """Try to find the YouTube URL for an episode using yt-dlp search."""
    try:
        query = f"{podcast_name} {episode_title}"
        cmd = [
            "yt-dlp",
            f"ytsearch1:{query}",
            "--get-url",
            "--get-id",
            "--no-download",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0 and result.stdout.strip():
            # The first line should be the video ID
            video_id = result.stdout.strip().split("\n")[0]
            if len(video_id) == 11:
                return f"https://www.youtube.com/watch?v={video_id}"
    except Exception:
        pass
    return None


def get_transcript(episode_data: dict) -> dict:
    """
    Get transcript using priority strategy:
    1. YouTube subtitles (if YouTube URL available)
    2. Search YouTube for the episode
    3. Return audio URL for Whisper/Claude fallback
    """
    title = episode_data.get("title", "")
    podcast = episode_data.get("podcast", "")
    youtube_url = episode_data.get("youtube_url")
    audio_url = episode_data.get("audio_url")

    # Strategy 1: Direct YouTube URL
    if youtube_url:
        result = get_youtube_transcript(youtube_url)
        if "transcript" in result:
            return result

    # Strategy 2: Search YouTube for the episode
    if not youtube_url:
        found_url = search_youtube_for_episode(podcast, title)
        if found_url:
            result = get_youtube_transcript(found_url)
            if "transcript" in result:
                result["youtube_url_found"] = found_url
                return result

    # Strategy 3: Return audio URL info for fallback methods
    if audio_url:
        return {
            "source": "audio_url",
            "audio_url": audio_url,
            "message": "No YouTube transcript available. Audio URL provided for Whisper transcription or Claude analysis.",
            "fallback_instructions": (
                "Option A: Use whisper locally - python3 -c \"import whisper; model=whisper.load_model('base'); result=model.transcribe('audio.mp3'); print(result['text'])\"\n"
                "Option B: Download and provide audio to Claude for direct analysis"
            ),
        }

    return {
        "error": "No transcript source available.",
        "title": title,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: get_transcript.py <episode_json>"}))
        sys.exit(1)

    episode_json = sys.argv[1]
    try:
        episode_data = json.loads(episode_json)
    except json.JSONDecodeError:
        print(json.dumps({"error": "Invalid JSON input"}))
        sys.exit(1)

    result = get_transcript(episode_data)
    print(json.dumps(result, ensure_ascii=False, indent=2))

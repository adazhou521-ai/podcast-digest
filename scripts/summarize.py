#!/usr/bin/env python3
"""Format transcript into a structured prompt for Claude to summarize."""

import sys
import json


SUMMARY_PROMPT_TEMPLATE = """Please analyze this podcast episode transcript and generate a structured summary.

**Podcast:** {podcast}
**Episode:** {title}
**Published:** {published}
**Duration:** {duration}

---

**Transcript:**
{transcript}

---

Please generate the summary in this exact format:

## {title}

**{podcast}** | {published} | {duration}

### One-Line Summary
[A single compelling sentence that captures the essence of this episode]

### Key Takeaways
1. [Key point 1]
2. [Key point 2]
3. [Key point 3]
4. [Key point 4]
5. [Key point 5]
[Add more if there are additional important points, up to 10]

### Core Insights
[2-3 paragraphs describing the deeper insights, themes, and novel ideas discussed]

### Notable Quotes
1. "[Exact or near-exact quote]" — [Speaker name if identifiable] [timestamp if available]
2. "[Quote]" — [Speaker] [timestamp]
3. "[Quote]" — [Speaker] [timestamp]
[3-5 quotes total]

### Resources Mentioned
- **Books:** [List any books mentioned]
- **Tools/Products:** [List any tools, apps, or products discussed]
- **People:** [List notable people mentioned or referenced]
- **Links/Papers:** [Any specific URLs, papers, or resources referenced]

### Who Should Listen
[One sentence describing who would benefit most from this episode and why]
"""


def create_summary_prompt(episode_data: dict, transcript: str) -> str:
    """Create a structured prompt for Claude to generate the summary."""
    return SUMMARY_PROMPT_TEMPLATE.format(
        podcast=episode_data.get("podcast", "Unknown Podcast"),
        title=episode_data.get("title", "Unknown Episode"),
        published=episode_data.get("published", "Unknown date"),
        duration=episode_data.get("duration", "Unknown"),
        transcript=transcript[:100000],  # Limit transcript length
    )


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(json.dumps({"error": "Usage: summarize.py <episode_json> <transcript_text_file>"}))
        sys.exit(1)

    try:
        episode_data = json.loads(sys.argv[1])
    except json.JSONDecodeError:
        print(json.dumps({"error": "Invalid episode JSON"}))
        sys.exit(1)

    transcript_file = sys.argv[2]
    try:
        with open(transcript_file, "r") as f:
            transcript = f.read()
    except FileNotFoundError:
        print(json.dumps({"error": f"Transcript file not found: {transcript_file}"}))
        sys.exit(1)

    prompt = create_summary_prompt(episode_data, transcript)
    print(prompt)

---
description: "Podcast Digest - 自动获取播客最新一期，转录并生成结构化摘要。支持 Lex Fridman、Huberman Lab、得意忘形、TBOY 等播客，可自定义添加。当用户提到 podcast digest、播客摘要、最新一期、latest episode、帮我看看XX播客、XX最新一期讲了什么、podcast summary、听播客、播客笔记 时使用此技能。即使用户只说某个播客名称加'最新'或'latest'也应触发。"
---

# Podcast Digest Skill

Automatically fetch the latest episode of a podcast, get transcripts, and generate structured summaries.

## Trigger Phrases
- "Lex Fridman 最新一期讲了什么"
- "帮我看看 Huberman Lab 最新一期"
- "得意忘形最新一期"
- "podcast digest [name]"
- "播客摘要"
- "latest episode of [podcast]"
- "添加播客 [name] [RSS URL]"
- "我关注的播客有哪些"
- "批量更新所有播客"

## Scripts Location
All scripts are in: `~/.claude/skills/podcast-digest/scripts/`
Config file: `~/.claude/skills/podcast-digest/config.yaml`

## Workflow

### Command: Get Latest Episode Summary

When user asks about a specific podcast's latest episode:

**Step 1: Fetch latest episode metadata**
```bash
python3 ~/.claude/skills/podcast-digest/scripts/fetch_latest.py fetch "<podcast_name>" 1
```
This returns JSON with title, date, audio URL, YouTube URL, etc.

If podcast not found in config:
1. Use WebSearch to find the podcast's RSS feed URL (search Apple Podcasts / 小宇宙 page)
2. Use WebFetch on the Apple Podcasts page to extract the feedUrl from metadata
3. Add it via `fetch_latest.py add "<name>" "<key>" "<rss_url>" "<youtube_channel>"`
4. Then fetch the latest episode

**Step 2: Get transcript (Priority Strategy)**

Try these sources IN ORDER until one succeeds:

**Priority 1: Podwise (best for Chinese podcasts, also works for English)**
- Navigate browser to `https://podwise.ai/dashboard/home`
- Search for the podcast name in the search bar
- Click "Podcasts" tab → find the podcast → click into it
- Find the target episode → click into it
- The episode page has tabs: Summary, Mindmap, Transcript, Clips, Keywords, Highlights, Shownotes
- Use `javascript_tool` to extract `document.body.innerText` for the Summary + Outlines
- If user is logged in, also grab Transcript tab content for full text
- Podwise URL pattern: `https://podwise.ai/dashboard/episodes/<id>`
- **Note:** Podwise is a dynamic SPA — must use Claude in Chrome browser tools, not WebFetch

**Priority 2: YouTube subtitles via yt-dlp (fast, free, best for English podcasts)**
```bash
python3 ~/.claude/skills/podcast-digest/scripts/get_transcript.py '<episode_json>'
```
Where `<episode_json>` is: `{"title": "...", "podcast": "...", "youtube_url": "...", "audio_url": "..."}`.
- If no direct YouTube URL, the script will search YouTube for the episode
- Parses VTT subtitles into clean text with timestamps
- Caches results in `~/.claude/skills/podcast-digest/cache/`

**Priority 3: Podcast website transcript page**
- Some podcasts (e.g., Lex Fridman) publish transcripts on their website
- Use WebFetch on the episode link to check for transcript content

**Priority 4: WebSearch for third-party notes/summaries**
- Search for episode title + "笔记/notes/summary/总结" on the web
- Check 即刻 (okjike.com), 小红书, blog posts for listener notes

**Priority 5: Audio URL fallback**
- Return audio URL for local Whisper transcription
- `pip install openai-whisper` → download audio → transcribe

**Step 3: Generate summary**
Read the transcript and generate a structured bilingual (中英文) summary with these sections:
- **🎯 一句话总结**: A single compelling sentence (Chinese + English)
- **📋 关键要点**: 5-10 detailed bullet points with context
- **💡 核心洞察**: 2-3 paragraphs of deeper analysis
- **🗣️ 精彩引用**: 3-5 direct quotes with timestamps
- **📚 提到的资源**: Books, tools, people, links categorized
- **🎬 适合谁听**: One sentence recommendation (Chinese + English)

For long-form deep-dive podcasts (like 得意忘形), also include:
- **完整内容框架（含时间轴）**: Part-by-part breakdown with timestamps and detailed descriptions

### Command: List Podcasts
When user asks "我关注的播客有哪些" or "list podcasts":
```bash
python3 ~/.claude/skills/podcast-digest/scripts/fetch_latest.py list
```

### Command: Add Podcast
When user says "添加播客 [name] [RSS URL]":
```bash
python3 ~/.claude/skills/podcast-digest/scripts/fetch_latest.py add "<name>" "<key>" "<rss_url>" "<youtube_channel>"
```
Where `<key>` is a lowercase kebab-case identifier derived from the name.

If user only provides the podcast name (no RSS URL):
1. WebSearch for `<podcast_name> RSS feed` or `<podcast_name> Apple Podcasts`
2. WebFetch the Apple Podcasts page to extract feedUrl from metadata
3. Add automatically

### Command: Batch Update
When user says "批量更新所有播客":
1. Run `fetch_latest.py list` to get all configured podcasts
2. For each podcast, run the full fetch → transcript → summary workflow
3. Present all summaries in sequence

## Output Format

Always present the summary in clean, readable markdown. Adapt detail level to podcast type:

**For short daily news podcasts (TBOY, etc.):** Concise story-by-story breakdown
**For long deep-dive podcasts (Lex Fridman, 得意忘形, etc.):** Full framework with timestamps, detailed insights, bilingual where appropriate

```
## [Episode Title]

**[Podcast Name]** | [Date] | [Duration]

### 🎯 一句话总结
[Summary in Chinese and English]

### 📋 关键要点
1. [Point with detail]
2. [Point with detail]
...

### 💡 核心洞察
[Paragraphs]

### 🗣️ 精彩引用
> "[Quote]" — [Speaker] [[Timestamp]]

### 📚 提到的资源
- **Books:** ...
- **Tools/Products:** ...
- **People:** ...

### 🎬 适合谁听
[Recommendation]
```

## Podwise Integration Details

Podwise (podwise.ai) is an AI-powered podcast platform that generates transcripts, summaries, mind maps, and highlights for podcast episodes. It is especially valuable for Chinese podcasts hosted on 小宇宙 (xiaoyuzhoufm.com) that have no YouTube version.

### How to use Podwise via browser:
1. Use `tabs_context_mcp` to get/create a browser tab
2. Navigate to `https://podwise.ai/dashboard/home`
3. Type podcast name in the search bar → click Search
4. Switch to "Podcasts" tab in results
5. Click the target podcast → find the episode
6. On the episode page, use `javascript_tool` with `document.body.innerText` to extract:
   - Summary (default tab)
   - Outlines with timestamps
7. If user is logged in, click "Transcript" tab for full text, "Highlights" for key moments

### Podwise episode URL pattern:
`https://podwise.ai/dashboard/episodes/<numeric_id>`

### When to prioritize Podwise:
- Chinese podcasts (小宇宙, 喜马拉雅, etc.)
- Podcasts without YouTube presence
- When yt-dlp fails to find subtitles

## Error Handling

- If podcast not found in config: search RSS feed automatically and offer to add it
- If RSS fetch fails: try WebSearch as fallback to find episode info
- If transcript not available from any source: use episode description + WebSearch for discussion content
- If Podwise shows "Sign in to continue": inform user they need to log in via browser, use partial content available
- If yt-dlp not installed: warn user and suggest `pip install yt-dlp`
- If feedparser not installed: warn user and suggest `pip install feedparser pyyaml`

## Dependencies
- Python 3.8+
- `feedparser` (pip install feedparser)
- `pyyaml` (pip install pyyaml)
- `yt-dlp` (pip install yt-dlp) - YouTube transcripts
- Claude in Chrome MCP tools - for Podwise browser automation
- `openai-whisper` (optional, pip install openai-whisper) - local transcription fallback

# Reeler — Zero-Cost Instagram Reel Automation

Generate ready-to-post Instagram Reels with one command.  
Trend analysis → AI script → voiceover → stock footage → assembled video.

## Quick Start

### 1. Install dependencies

```bash
cd ~/Documents/reeler
pip install -r requirements.txt
```

### 2. Get your (free) API keys

| Service | What for | Link |
|---------|----------|------|
| **Google Gemini** | Script writing + trend analysis | https://aistudio.google.com/apikey |
| **Pexels** | Stock video footage | https://www.pexels.com/api/ |

### 3. Configure

Edit `config.yaml` and paste your API keys:

```yaml
gemini_api_key: "your-gemini-key-here"
pexels_api_key: "your-pexels-key-here"
```

Customise the niche, audience, voice, and video settings to match your content.

### 4. Run

```bash
# Full pipeline (scrape trends → generate reel)
python run.py

# Skip trends, use a specific topic
python run.py --topic "5 morning habits that changed my life"

# Skip scraping, just use your niche config
python run.py --no-trends
```

A finished reel + caption drops into `output/<timestamp>/`:

```
output/2026-02-11_09-30-00/
├── reel.mp4        ← upload this to Instagram
├── caption.txt     ← copy-paste this as your caption
└── script.json     ← the full script for reference
```

## How It Works

```
┌─────────────────────┐
│  1. TREND SCRAPER   │  instaloader → scrapes top posts
│     (optional)      │  Gemini → analyses patterns
└─────────┬───────────┘
          │
┌─────────▼───────────┐
│  2. SCRIPT WRITER   │  Gemini → hook, voiceover,
│                     │  caption, hashtags, visual cues
└─────────┬───────────┘
          │
┌─────────▼───────────┐
│  3. VOICEOVER       │  edge-tts → neural speech
│                     │  + word-level subtitle timing
└─────────┬───────────┘
          │
┌─────────▼───────────┐
│  4. FOOTAGE         │  Pexels API → royalty-free
│                     │  portrait stock video
└─────────┬───────────┘
          │
┌─────────▼───────────┐
│  5. ASSEMBLER       │  MoviePy + Pillow
│                     │  → 1080×1920 reel with
│                     │  subtitles, hook text, audio
└─────────┬───────────┘
          │
     reel.mp4 + caption.txt
```

## Voice Options

Set `tts_voice` in `config.yaml`. Popular choices:

| Voice | Style |
|-------|-------|
| `en-US-ChristopherNeural` | Male, clear, authoritative |
| `en-US-GuyNeural` | Male, casual, friendly |
| `en-US-JennyNeural` | Female, warm, professional |
| `en-US-AriaNeural` | Female, expressive, engaging |
| `en-GB-RyanNeural` | Male, British accent |
| `en-GB-SoniaNeural` | Female, British accent |
| `en-IN-PrabhatNeural` | Male, Indian English |
| `en-IN-NeerjaNeural` | Female, Indian English |

Full list: run `python -c "import asyncio, edge_tts; asyncio.run(edge_tts.list_voices())"` 

## Cost Breakdown

| Component | Tool | Cost |
|-----------|------|------|
| Trend analysis | instaloader | Free (open source) |
| Script + analysis | Gemini Flash API | Free (1 500 req/day) |
| Voiceover | edge-tts | Free (no limits) |
| Stock footage | Pexels API | Free (no limits) |
| Video assembly | MoviePy + Pillow | Free (open source) |
| Subtitles | edge-tts word timing | Free |
| **Total** | | **$0** |

## Troubleshooting

**MoviePy / FFmpeg errors**  
MoviePy bundles FFmpeg via `imageio-ffmpeg`. If you see codec errors:
```bash
brew install ffmpeg   # macOS
```

**Instaloader rate-limited**  
Instagram may throttle unauthenticated scraping.  Use `--no-trends` or `--topic` to skip scraping.

**Gemini JSON parse error**  
Occasionally Gemini returns malformed JSON. Just re-run — it usually works on retry.

## Project Structure

```
reeler/
├── run.py              # main entry point
├── config.yaml         # your settings
├── requirements.txt    # Python dependencies
├── src/
│   ├── trends.py       # trend scraping + analysis
│   ├── scriptwriter.py # AI script generation
│   ├── voice.py        # TTS voiceover + subtitles
│   ├── footage.py      # stock footage download
│   ├── assembler.py    # video assembly
│   └── utils.py        # shared utilities
└── output/             # generated reels land here
```

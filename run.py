#!/usr/bin/env python3
"""
Reeler — Zero-cost Instagram Reel automation pipeline.

Usage:
    python run.py                         # analyse trends → generate reel
    python run.py --topic "morning habits"  # skip trends, use specific topic
    python run.py --no-trends             # skip scraping, use niche context
    python run.py --topic "..." --ai-character "cute girl in red dress"
"""

import argparse
import asyncio
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

import yaml

from src.assembler import VideoAssembler
from src.footage import FootageFetcher
from src.scriptwriter import ScriptWriter
from src.trends import TrendAnalyzer
from src.utils import print_banner, print_error, print_step, print_success
from src.voice import VoiceGenerator

ROOT = Path(__file__).resolve().parent


def load_config(path: str) -> dict:
    config_path = ROOT / path
    if not config_path.exists():
        print_error(f"Config file not found: {config_path}")
        sys.exit(1)
    with open(config_path) as f:
        return yaml.safe_load(f)


def validate_keys_gemini_only(config: dict) -> None:
    """Validate only the Gemini key (used when --ai-character skips Pexels)."""
    if config.get("gemini_api_key", "").startswith("YOUR_"):
        print_error(
            "Set your Gemini API key in config.yaml\n"
            "  Get one free → https://aistudio.google.com/apikey"
        )
        sys.exit(1)


def validate_keys(config: dict) -> None:
    validate_keys_gemini_only(config)
    if config.get("pexels_api_key", "").startswith("YOUR_"):
        print_error(
            "Set your Pexels API key in config.yaml\n"
            "  Get one free → https://www.pexels.com/api/"
        )
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reeler — generate a ready-to-post Instagram Reel"
    )
    parser.add_argument(
        "--topic",
        type=str,
        default=None,
        help="Specific topic for the reel (skips trend analysis)",
    )
    parser.add_argument(
        "--no-trends",
        action="store_true",
        help="Skip trend scraping entirely (uses niche from config)",
    )
    parser.add_argument(
        "--ai-character",
        type=str,
        default=None,
        help=(
            "AI character description — uses Gemini to generate character "
            "images instead of stock footage "
            '(e.g. "a cute Indian girl in colorful Bollywood outfit")'
        ),
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config.yaml",
        help="Path to config file (default: config.yaml)",
    )
    args = parser.parse_args()

    print_banner()

    # ── Config ───────────────────────────────────────────
    config = load_config(args.config)
    # Pexels key is only required when NOT using AI character
    if args.ai_character:
        validate_keys_gemini_only(config)
    else:
        validate_keys(config)

    # ── Output dirs ──────────────────────────────────────
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_dir = ROOT / config.get("output_dir", "output") / ts
    temp_dir = ROOT / "temp" / ts
    output_dir.mkdir(parents=True, exist_ok=True)
    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        # ── Step 1: Trend Context ────────────────────────
        if args.topic:
            print_step("Topic provided", args.topic)
            trend_context = (
                f"Create a reel about: {args.topic}\n"
                f"Niche: {config['niche']}\n"
                f"Target audience: {config['target_audience']}\n"
                f"Style: {config['content_style']}"
            )
        elif args.no_trends:
            print_step("Skipping trends", "using niche context from config")
            trend_context = (
                f"Niche: {config['niche']}. "
                f"Target audience: {config['target_audience']}. "
                f"Style: {config['content_style']}. "
                f"Generate content based on current best practices for "
                f"viral Instagram Reels in this niche."
            )
        else:
            print_step("Analysing trends...")
            analyzer = TrendAnalyzer(config)
            trend_context = analyzer.analyze()

        # ── Step 2: Script ───────────────────────────────
        print_step("Writing script...")
        writer = ScriptWriter(config)
        script = writer.generate(
            trend_context, character_desc=args.ai_character
        )

        # Save script for reference
        with open(output_dir / "script.json", "w") as f:
            json.dump(script, f, indent=2, ensure_ascii=False)

        # ── Step 3: Voiceover ────────────────────────────
        print_step("Generating voiceover...")
        voice = VoiceGenerator(config)
        voiceover_path, subtitles = asyncio.run(
            voice.generate(script["voiceover_text"], temp_dir)
        )

        # ── Step 4: Visuals ──────────────────────────────
        if args.ai_character:
            print_step(
                "Generating AI character images...",
                args.ai_character,
            )
            from src.ai_image import AIImageGenerator

            ai_gen = AIImageGenerator(config)
            footage_paths = ai_gen.generate(
                character_desc=args.ai_character,
                scene_prompts=script["visual_keywords"],
                output_dir=temp_dir,
            )
        else:
            print_step("Fetching stock footage...")
            fetcher = FootageFetcher(config)
            footage_paths = fetcher.fetch(
                script["visual_keywords"], temp_dir
            )

        # ── Step 5: Assemble ─────────────────────────────
        print_step("Assembling reel...")
        assembler = VideoAssembler(config)
        video_path = assembler.assemble(
            footage_paths=footage_paths,
            voiceover_path=voiceover_path,
            subtitles=subtitles,
            hook_text=script["hook"],
            output_path=output_dir / "reel.mp4",
        )

        # ── Step 6: Caption ──────────────────────────────
        caption_text = (
            f"{script['caption']}\n\n"
            f"{' '.join(script['hashtags'])}"
        )
        (output_dir / "caption.txt").write_text(caption_text, encoding="utf-8")

        # ── Done ─────────────────────────────────────────
        print("\n" + "═" * 42)
        print_success("REEL READY!")
        print_success(f"Video  → {output_dir / 'reel.mp4'}")
        print_success(f"Caption → {output_dir / 'caption.txt'}")
        print_success(f"Script → {output_dir / 'script.json'}")
        print("═" * 42 + "\n")

    except KeyboardInterrupt:
        print_error("\nAborted by user.")
        sys.exit(130)

    except Exception as e:
        print_error(f"Pipeline failed: {e}")
        raise

    finally:
        # Clean up temp files
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()

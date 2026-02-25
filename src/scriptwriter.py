"""
Script Writer — Generate a structured reel script using Gemini.

Takes trend context (or a direct topic) and produces a complete
script with: hook, voiceover text, visual keywords, caption, hashtags.
"""

import json
import re

from google import genai

from src.utils import print_success


class ScriptWriter:
    def __init__(self, config: dict):
        self.config = config
        self.client = genai.Client(api_key=config["gemini_api_key"])
        self.model = config.get("gemini_model", "gemini-2.0-flash")

    # ── Generation ───────────────────────────────────────

    def generate(
        self, trend_context: str, character_desc: str | None = None
    ) -> dict:
        """
        Generate a full reel script.

        Parameters
        ----------
        trend_context : trend analysis or topic context
        character_desc : optional AI character description — when provided,
                         visual_keywords become scene descriptions featuring
                         that character instead of generic stock-footage terms.

        Returns dict with keys:
            hook, voiceover_text, visual_keywords, caption, hashtags
        """
        duration = self.config.get("video_duration", 30)

        if character_desc:
            visual_rule = (
                f"- visual_keywords: 5-8 scene descriptions for an AI character.\n"
                f"  The character is: {character_desc}\n"
                f"  Each keyword must describe a specific SCENE / POSE / ACTION "
                f"featuring this character.\n"
                f'  Examples: "{character_desc} smiling confidently at camera", '
                f'"{character_desc} walking through city streets at golden hour".\n'
                f"  Keep descriptions vivid and visual — they will be used to "
                f"generate AI images."
            )
        else:
            visual_rule = (
                "- visual_keywords: 5-8 specific terms for stock footage search "
                '(e.g. "woman typing on laptop", "sunrise over city").'
            )

        prompt = f"""You are a world-class Instagram Reels scriptwriter.

CONTEXT / TREND ANALYSIS:
{trend_context}

BRIEF:
- Niche: {self.config['niche']}
- Target audience: {self.config['target_audience']}
- Style: {self.config['content_style']}
- Target duration: ~{duration} seconds

TASK — produce a JSON object with EXACTLY these keys:

{{
  "hook": "A punchy opening line (max 12 words) that stops the scroll",
  "voiceover_text": "The full voiceover script. {duration} seconds ≈ {int(duration * 2.5)} words. Use short sentences. Conversational tone. End with a CTA (follow / save / share).",
  "visual_keywords": ["scene description 1", "scene description 2", "..."],
  "caption": "Engaging Instagram caption (2-3 sentences with a question or CTA)",
  "hashtags": ["#tag1", "#tag2", "..."]
}}

RULES:
- hook must create curiosity, shock, or a knowledge gap in under 3 seconds.
- voiceover_text must sound natural when spoken aloud — no emojis, no markdown.
{visual_rule}
- hashtags: 12-15 total — mix 5 large (>1 M posts) and 7-10 niche tags.
- Return ONLY the JSON object. No explanation, no markdown fences."""

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
        )
        script = self._parse_json(response.text)
        self._validate(script)
        print_success(f"Script generated — hook: \"{script['hook'][:50]}...\"")
        return script

    # ── Parsing ──────────────────────────────────────────

    @staticmethod
    def _parse_json(text: str) -> dict:
        """Extract JSON from Gemini response (handles markdown fences)."""
        # Try: fenced code block
        for pattern in [
            r"```json\s*\n(.*?)\n\s*```",
            r"```\s*\n(.*?)\n\s*```",
        ]:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    continue

        # Try: raw JSON object
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        raise ValueError(
            f"Could not parse JSON from Gemini response:\n{text[:300]}"
        )

    @staticmethod
    def _validate(script: dict) -> None:
        """Ensure all required keys are present."""
        required = ["hook", "voiceover_text", "visual_keywords", "caption", "hashtags"]
        missing = [k for k in required if k not in script]
        if missing:
            raise ValueError(f"Script is missing keys: {missing}")

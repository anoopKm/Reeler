"""
AI Image Generator — Create AI character images using Gemini.

Uses Gemini's image generation model to create character images
that are used as video backgrounds with Ken Burns motion effects.
Completely free with the same Gemini API key used for script writing.
"""

import io
import re
import time
from pathlib import Path

from PIL import Image
from google import genai
from google.genai import types

from src.utils import print_success, print_warning


class AIImageGenerator:
    # Gemini image generation has tight free-tier rate limits.
    # We wait between requests to avoid 429 errors.
    DELAY_BETWEEN_REQUESTS = 12  # seconds

    def __init__(self, config: dict):
        self.client = genai.Client(api_key=config["gemini_api_key"])
        self.model = config.get(
            "image_model", "gemini-2.0-flash-exp-image-generation"
        )
        res = config.get("resolution", [1080, 1920])
        self.width = res[0]
        self.height = res[1]

    # ── Single image generation with retry ────────────────

    def _generate_one(self, prompt: str, filepath: str, retries: int = 2) -> bool:
        """Generate a single image. Returns True on success."""
        for attempt in range(1 + retries):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_modalities=["IMAGE", "TEXT"],
                    ),
                )

                if response.candidates:
                    for part in response.candidates[0].content.parts:
                        if hasattr(part, "inline_data") and part.inline_data:
                            img = Image.open(io.BytesIO(part.inline_data.data))
                            img = img.convert("RGB")
                            img = img.resize(
                                (self.width, self.height), Image.LANCZOS
                            )
                            img.save(filepath, "PNG")
                            return True
                return False

            except Exception as e:
                err_str = str(e)
                # On rate-limit, extract retry delay and wait
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    wait = self._parse_retry_delay(err_str)
                    if attempt < retries:
                        print_warning(
                            f"Rate limited — waiting {wait}s before retry "
                            f"({attempt + 1}/{retries})..."
                        )
                        time.sleep(wait)
                        continue
                raise

        return False

    @staticmethod
    def _parse_retry_delay(error_text: str) -> int:
        """Extract the retry delay from a 429 error message."""
        match = re.search(r"retry in (\d+)", error_text, re.IGNORECASE)
        return int(match.group(1)) + 2 if match else 35

    # ── Public API ───────────────────────────────────────

    def generate(
        self,
        character_desc: str,
        scene_prompts: list[str],
        output_dir: Path,
    ) -> list[str]:
        """
        Generate AI character images for each scene prompt.

        Parameters
        ----------
        character_desc : description of the AI character
        scene_prompts : scene descriptions from the script's visual_keywords
        output_dir : where to save generated images

        Returns
        -------
        list[str]  paths to the generated image files
        """
        output_str = str(output_dir)
        paths: list[str] = []
        total = min(len(scene_prompts), 5)

        for i, scene in enumerate(scene_prompts[:total]):
            # Wait between requests to respect rate limits
            if i > 0:
                print_warning(
                    f"Waiting {self.DELAY_BETWEEN_REQUESTS}s (rate-limit cooldown)..."
                )
                time.sleep(self.DELAY_BETWEEN_REQUESTS)

            try:
                prompt = (
                    f"Generate a stunning portrait-oriented (9:16 vertical aspect ratio) "
                    f"photograph-style image.\n"
                    f"Subject: {character_desc}.\n"
                    f"Scene / action: {scene}.\n"
                    f"Style: cinematic lighting, vibrant saturated colors, shallow depth "
                    f"of field, professional Instagram-quality, hyper-detailed.\n"
                    f"The image MUST be vertical / portrait orientation."
                )
                filepath = str(Path(output_str) / f"ai_char_{i}.png")

                if self._generate_one(prompt, filepath):
                    paths.append(filepath)
                    print_success(
                        f"AI image {i + 1}/{total}: \"{scene[:50]}\""
                    )
                else:
                    print_warning(f"No image returned for: \"{scene[:50]}\"")

            except Exception as e:
                print_warning(f"AI image failed for \"{scene[:50]}\": {e}")

        if not paths:
            print_warning("No AI images generated — will use gradient background")

        return paths

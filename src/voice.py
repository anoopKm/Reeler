"""
Voice Generator — Create voiceover audio with word-level subtitle timing.

Uses Microsoft Edge TTS (edge-tts) which is completely free, requires
no API key, and supports 300+ high-quality neural voices.
"""

import asyncio
from pathlib import Path

import edge_tts

from src.utils import print_success


class VoiceGenerator:
    def __init__(self, config: dict):
        self.voice = config.get("tts_voice", "en-US-ChristopherNeural")
        self.rate = config.get("tts_rate", "+0%")

    # ── Generation ───────────────────────────────────────

    async def generate(
        self, text: str, output_dir: Path
    ) -> tuple[str, list[dict]]:
        """
        Generate voiceover MP3 and extract word-level timing.

        Returns:
            (path_to_mp3, subtitle_groups)

        Each subtitle group is:
            {"text": "a few words", "start": 0.5, "end": 1.2}
        """
        output_path = str(Path(output_dir) / "voiceover.mp3")
        communicate = edge_tts.Communicate(text, self.voice, rate=self.rate)

        word_timings: list[dict] = []

        with open(output_path, "wb") as f:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    word_timings.append(
                        {
                            "text": chunk["text"],
                            "start": chunk["offset"] / 1e7,       # ticks → sec
                            "duration": chunk["duration"] / 1e7,
                        }
                    )

        # Group words into readable subtitle phrases
        if word_timings:
            subtitles = self._group_words(word_timings, words_per_group=4)
        else:
            # Fallback: evenly-spaced subtitles from raw text
            subtitles = self._fallback_subtitles(text)

        print_success(
            f"Voiceover generated ({len(word_timings)} words, "
            f"{len(subtitles)} subtitle groups)"
        )
        return output_path, subtitles

    # ── Subtitle Grouping ────────────────────────────────

    @staticmethod
    def _group_words(
        timings: list[dict], words_per_group: int = 4
    ) -> list[dict]:
        """Group word-level timings into readable subtitle phrases."""
        groups: list[dict] = []
        for i in range(0, len(timings), words_per_group):
            chunk = timings[i : i + words_per_group]
            text = " ".join(w["text"] for w in chunk)
            start = chunk[0]["start"]
            end = chunk[-1]["start"] + chunk[-1]["duration"]
            groups.append({"text": text, "start": start, "end": end})
        return groups

    @staticmethod
    def _fallback_subtitles(
        text: str, total_duration: float = 30.0, words_per_group: int = 4
    ) -> list[dict]:
        """Create evenly-spaced subtitles as a fallback."""
        words = text.split()
        groups: list[dict] = []
        n_groups = max(1, len(words) // words_per_group)
        dt = total_duration / n_groups

        for i in range(0, len(words), words_per_group):
            idx = i // words_per_group
            groups.append(
                {
                    "text": " ".join(words[i : i + words_per_group]),
                    "start": idx * dt,
                    "end": (idx + 1) * dt,
                }
            )
        return groups

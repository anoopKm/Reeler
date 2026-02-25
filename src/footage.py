"""
Footage Fetcher — Download royalty-free stock video from Pexels.

The Pexels API is completely free (just needs a free API key).
Videos are royalty-free and require no attribution.
"""

import os
from pathlib import Path

import requests

from src.utils import print_success, print_warning


class FootageFetcher:
    BASE_URL = "https://api.pexels.com/videos/search"

    def __init__(self, config: dict):
        self.api_key = config["pexels_api_key"]
        self.headers = {"Authorization": self.api_key}

    # ── Search ───────────────────────────────────────────

    def _search(
        self,
        query: str,
        orientation: str = "portrait",
        per_page: int = 3,
    ) -> list[dict]:
        """Search Pexels for videos matching a query."""
        params = {
            "query": query,
            "orientation": orientation,
            "per_page": per_page,
            "size": "medium",
        }
        resp = requests.get(
            self.BASE_URL, headers=self.headers, params=params, timeout=15
        )
        resp.raise_for_status()
        return resp.json().get("videos", [])

    # ── Download ─────────────────────────────────────────

    @staticmethod
    def _pick_best_file(video: dict) -> dict | None:
        """Choose the best video file (HD, then SD, then anything)."""
        files = video.get("video_files", [])
        if not files:
            return None

        # Prefer HD quality
        for quality in ("hd", "sd"):
            matches = [
                f
                for f in files
                if f.get("quality") == quality and f.get("file_type") == "video/mp4"
            ]
            if matches:
                # Prefer smaller width (portrait) when available
                matches.sort(key=lambda f: f.get("width", 9999))
                return matches[0]

        # Fallback: first mp4
        mp4s = [f for f in files if f.get("file_type") == "video/mp4"]
        return mp4s[0] if mp4s else files[0]

    def _download(self, video: dict, output_dir: str) -> str | None:
        """Download a single video to disk."""
        vfile = self._pick_best_file(video)
        if not vfile:
            return None

        url = vfile["link"]
        filename = f"footage_{video['id']}.mp4"
        filepath = os.path.join(output_dir, filename)

        resp = requests.get(url, stream=True, timeout=60)
        resp.raise_for_status()
        with open(filepath, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)

        return filepath

    # ── Public API ───────────────────────────────────────

    def fetch(self, keywords: list[str], output_dir: Path) -> list[str]:
        """
        Search and download stock footage for each keyword.

        Downloads 1 video per keyword, up to 5 keywords.
        Returns list of local file paths.
        """
        output_str = str(output_dir)
        paths: list[str] = []

        for kw in keywords[:5]:
            try:
                videos = self._search(kw, per_page=2)
                if not videos:
                    # Retry without portrait constraint
                    videos = self._search(kw, orientation="landscape", per_page=2)

                if videos:
                    path = self._download(videos[0], output_str)
                    if path:
                        paths.append(path)
                        print_success(f"Downloaded footage: \"{kw}\"")
                    else:
                        print_warning(f"No downloadable file for: \"{kw}\"")
                else:
                    print_warning(f"No footage found for: \"{kw}\"")

            except Exception as e:
                print_warning(f"Footage fetch failed for \"{kw}\": {e}")

        if not paths:
            print_warning("No footage downloaded — will use gradient background")

        return paths

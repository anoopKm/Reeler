"""
Trend Scraper — Discover trending reel patterns from Instagram.

Uses instaloader to scrape public posts from hashtags, then feeds
the data to Gemini for pattern analysis.  Falls back gracefully
if scraping is blocked or rate-limited.
"""

import json
import time

import instaloader
from google import genai

from src.utils import print_success, print_warning


class TrendAnalyzer:
    def __init__(self, config: dict):
        self.config = config
        self.client = genai.Client(api_key=config["gemini_api_key"])
        self.model = config.get("gemini_model", "gemini-2.0-flash")
        self.loader = instaloader.Instaloader(
            download_pictures=False,
            download_videos=False,
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            compress_json=False,
        )

    # ── Scraping ─────────────────────────────────────────

    def _scrape_hashtag(self, hashtag: str, limit: int = 15) -> list[dict]:
        """Scrape recent top posts from a single hashtag."""
        posts = []
        try:
            ht = instaloader.Hashtag.from_name(self.loader.context, hashtag)
            for post in ht.get_top_posts():
                if len(posts) >= limit:
                    break
                posts.append(
                    {
                        "caption": (post.caption or "")[:500],
                        "likes": post.likes,
                        "comments": post.comments,
                        "is_video": post.is_video,
                        "views": post.video_view_count if post.is_video else 0,
                    }
                )
                time.sleep(0.3)  # be polite
        except Exception as e:
            print_warning(f"Could not scrape #{hashtag}: {e}")
        return posts

    # ── Analysis ─────────────────────────────────────────

    def _analyze_with_gemini(self, posts: list[dict]) -> str:
        """Send scraped posts to Gemini for pattern analysis."""
        # Sort by engagement (comments weighted 3x)
        posts.sort(
            key=lambda p: p.get("likes", 0) + p.get("comments", 0) * 3,
            reverse=True,
        )
        top = posts[:10]

        prompt = f"""You are a viral Instagram Reels strategist.

Analyze these top-performing Instagram posts and extract actionable patterns
for creating a new viral reel.

Posts data:
{json.dumps(top, indent=2)}

Niche: {self.config['niche']}
Target audience: {self.config['target_audience']}

Return a concise analysis (max 200 words) covering:
1. Common hooks / opening patterns
2. Content themes with highest engagement
3. Caption and CTA styles
4. One specific topic recommendation for the NEXT reel to create

Be concrete and specific — no generic advice."""

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
        )
        return response.text

    # ── Public API ───────────────────────────────────────

    def analyze(self) -> str:
        """
        Run the full trend-analysis pipeline.

        Returns a context string for the script writer.  If scraping fails
        entirely, returns a fallback context so the pipeline can continue.
        """
        hashtags = self.config.get("trend_sources", {}).get("hashtags", [])
        all_posts: list[dict] = []

        for tag in hashtags:
            posts = self._scrape_hashtag(tag)
            all_posts.extend(posts)
            print_success(f"#{tag}: scraped {len(posts)} posts")

        if all_posts:
            analysis = self._analyze_with_gemini(all_posts)
            print_success(f"Trend analysis complete ({len(all_posts)} posts analyzed)")
            return analysis

        # Fallback — no data scraped
        print_warning("No trend data scraped — using niche context only")
        return (
            f"Niche: {self.config['niche']}. "
            f"Target audience: {self.config['target_audience']}. "
            f"Style: {self.config['content_style']}. "
            f"Generate content based on current best practices for viral "
            f"Instagram Reels in this niche."
        )

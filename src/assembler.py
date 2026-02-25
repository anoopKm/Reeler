"""
Video Assembler — Stitch footage, voiceover, and subtitles into a reel.

Uses MoviePy for video compositing and Pillow for text rendering
(no ImageMagick dependency required).
"""

import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from src.utils import load_font, print_success, print_warning

# ── MoviePy version compatibility ────────────────────────
try:
    from moviepy import (
        AudioFileClip,
        ColorClip,
        CompositeVideoClip,
        ImageClip,
        VideoClip,
        VideoFileClip,
        concatenate_videoclips,
    )

    _V2 = True
except ImportError:
    from moviepy.editor import (  # type: ignore[no-redef]
        AudioFileClip,
        ColorClip,
        CompositeVideoClip,
        ImageClip,
        VideoClip,
        VideoFileClip,
        concatenate_videoclips,
    )

    _V2 = False

_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")


# ── Compat helpers ───────────────────────────────────────

def _set(clip, **kw):
    """Version-agnostic clip property setter."""
    for key, val in kw.items():
        if _V2:
            clip = getattr(clip, f"with_{key}")(val)
        else:
            clip = getattr(clip, f"set_{key}")(val)
    return clip


def _resize(clip, **kw):
    return clip.resized(**kw) if _V2 else clip.resize(**kw)


def _subclip(clip, start, end):
    return clip.subclipped(start, end) if _V2 else clip.subclip(start, end)


def _crop(clip, **kw):
    return clip.cropped(**kw) if _V2 else clip.crop(**kw)


# ── Main class ───────────────────────────────────────────

class VideoAssembler:
    def __init__(self, config: dict):
        res = config.get("resolution", [1080, 1920])
        self.W = res[0]
        self.H = res[1]
        self.fps = config.get("fps", 30)

        # Pre-load fonts
        self.subtitle_font = load_font(52)
        self.hook_font = load_font(68)

    # ── Text rendering (Pillow) ──────────────────────────

    def _wrap_text(self, text: str, font, max_width: int) -> list[str]:
        """Word-wrap text to fit within max_width pixels."""
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            test = f"{current} {word}".strip()
            bbox = font.getbbox(test)
            if bbox[2] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines or [text]

    def _render_text(
        self,
        text: str,
        font,
        color: tuple = (255, 255, 255, 255),
        bg: tuple | None = (0, 0, 0, 170),
        max_width: int | None = None,
        padding: int = 24,
    ) -> np.ndarray:
        """Render text onto a transparent RGBA numpy array."""
        if max_width is None:
            max_width = self.W - 80

        lines = self._wrap_text(text, font, max_width)
        line_h = font.getbbox("Ay")[3] - font.getbbox("Ay")[1] + 14
        total_h = len(lines) * line_h + padding * 2

        # Find widest line for bg box
        widths = []
        for ln in lines:
            bb = font.getbbox(ln)
            widths.append(bb[2] - bb[0])
        box_w = max(widths) + padding * 2

        img = Image.new("RGBA", (box_w, total_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Background pill
        if bg:
            draw.rounded_rectangle(
                [0, 0, box_w, total_h], radius=18, fill=bg
            )

        # Draw text centered per line
        y = padding
        for ln in lines:
            bb = font.getbbox(ln)
            tw = bb[2] - bb[0]
            x = (box_w - tw) // 2
            # Outline / shadow (draw offset copies in black)
            for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, 2)]:
                draw.text((x + dx, y + dy), ln, fill=(0, 0, 0, 220), font=font)
            draw.text((x, y), ln, fill=color, font=font)
            y += line_h

        return np.array(img)

    # ── Clip building ────────────────────────────────────

    def _resize_to_portrait(self, clip) -> object:
        """Resize any video clip to fill the 9:16 canvas (center crop)."""
        target_ratio = self.W / self.H
        clip_ratio = clip.w / clip.h

        if clip_ratio > target_ratio:
            # Source is wider → match height, crop width
            clip = _resize(clip, height=self.H)
            excess = clip.w - self.W
            clip = _crop(
                clip,
                x1=int(excess / 2), x2=int(clip.w - excess / 2),
                y1=0, y2=self.H,
            )
        else:
            # Source is taller → match width, crop height
            clip = _resize(clip, width=self.W)
            excess = clip.h - self.H
            clip = _crop(
                clip,
                x1=0, x2=self.W,
                y1=int(excess / 2), y2=int(clip.h - excess / 2),
            )
        return clip

    def _image_to_clip(self, image_path: str, duration: float = 6.0):
        """Create a video clip from a static image with slow Ken Burns zoom."""
        img = Image.open(image_path).convert("RGB")
        # Prepare oversized image — extra 15 % gives zoom headroom
        pad = 1.15
        large = img.resize(
            (int(self.W * pad), int(self.H * pad)), Image.LANCZOS
        )
        arr = np.array(large)
        lh, lw = arr.shape[:2]
        w, h = self.W, self.H
        clip_dur = max(duration, 0.1)

        def make_frame(t):
            progress = t / clip_dur
            # Shrink the crop window over time → slow zoom-in effect
            s = 1.0 - 0.13 * progress
            cw = max(1, int(w * pad * s))
            ch = max(1, int(h * pad * s))
            x = max(0, (lw - cw) // 2)
            y = max(0, (lh - ch) // 2)
            crop = arr[y : y + ch, x : x + cw]
            return np.array(
                Image.fromarray(crop).resize((w, h), Image.LANCZOS)
            )

        return VideoClip(make_frame, duration=duration)

    def _build_background(self, footage_paths: list[str], duration: float):
        """Build a continuous background clip from downloaded footage."""
        if not footage_paths:
            return self._gradient_bg(duration)

        is_images = footage_paths[0].lower().endswith(_IMAGE_EXTS)
        clips = []

        if is_images:
            # AI-generated images — divide duration equally, add zoom
            clip_dur = duration / max(len(footage_paths), 1)
            for fp in footage_paths:
                try:
                    c = self._image_to_clip(fp, duration=clip_dur)
                    clips.append(c)
                except Exception as e:
                    print_warning(f"Skipping image {fp}: {e}")
        else:
            # Stock video clips
            for fp in footage_paths:
                try:
                    c = VideoFileClip(fp)
                    c = self._resize_to_portrait(c)
                    clips.append(c)
                except Exception as e:
                    print_warning(f"Skipping clip {fp}: {e}")

        if not clips:
            return self._gradient_bg(duration)

        # Loop video clips if needed (images already sized correctly)
        if not is_images:
            total = sum(c.duration for c in clips)
            pool = list(clips)
            while total < duration:
                for c in list(pool):
                    clips.append(c)
                    total += c.duration
                    if total >= duration:
                        break

        bg = concatenate_videoclips(clips, method="compose")
        bg = _subclip(bg, 0, min(duration, bg.duration))
        return bg

    def _gradient_bg(self, duration: float):
        """Create a dark gradient fallback background."""
        grad = np.zeros((self.H, self.W, 3), dtype=np.uint8)
        for y in range(self.H):
            p = y / self.H
            grad[y, :] = [int(15 + 25 * p), int(10 + 15 * p), int(35 + 45 * p)]

        clip = ImageClip(grad)
        clip = _set(clip, duration=duration)
        return clip

    # ── Assembly ─────────────────────────────────────────

    def assemble(
        self,
        footage_paths: list[str],
        voiceover_path: str,
        subtitles: list[dict],
        hook_text: str,
        output_path: Path,
    ) -> str:
        """
        Assemble the final reel MP4.

        Parameters
        ----------
        footage_paths : downloaded B-roll file paths
        voiceover_path : path to voiceover MP3
        subtitles : list of {"text", "start", "end"} dicts
        hook_text : the opening hook line
        output_path : where to write the final .mp4

        Returns
        -------
        str  path to the finished video
        """
        audio = AudioFileClip(str(voiceover_path))
        total_dur = audio.duration

        # 1. Background video
        bg = self._build_background(footage_paths, total_dur)

        layers = [bg]

        # 2. Dim overlay behind hook (first 4 s)
        hook_dur = min(4.0, total_dur)
        dim = ColorClip(
            size=(self.W, self.H), color=(0, 0, 0)
        )
        dim = _set(dim, duration=hook_dur, start=0, opacity=0.45)
        layers.append(dim)

        # 3. Hook text
        hook_arr = self._render_text(
            hook_text, self.hook_font,
            color=(255, 255, 255, 255),
            bg=(0, 0, 0, 190),
        )
        hook_clip = ImageClip(hook_arr)
        hook_clip = _set(
            hook_clip,
            duration=hook_dur,
            start=0,
            position=("center", int(self.H * 0.35)),
        )
        layers.append(hook_clip)

        # 4. Subtitles
        for sub in subtitles:
            if sub["start"] >= total_dur:
                break
            arr = self._render_text(
                sub["text"], self.subtitle_font,
                color=(255, 255, 255, 255),
                bg=(0, 0, 0, 160),
            )
            sc = ImageClip(arr)
            dur = min(sub["end"], total_dur) - sub["start"]
            if dur <= 0:
                continue
            sc = _set(
                sc,
                start=sub["start"],
                duration=dur,
                position=("center", int(self.H * 0.78)),
            )
            layers.append(sc)

        # 5. Composite
        final = CompositeVideoClip(layers, size=(self.W, self.H))
        final = _set(final, audio=audio)

        # 6. Export
        out = str(output_path)
        final.write_videofile(
            out,
            fps=self.fps,
            codec="libx264",
            audio_codec="aac",
            logger="bar",
        )

        # Cleanup
        try:
            audio.close()
            bg.close()
            final.close()
        except Exception:
            pass

        print_success(f"Video exported → {out}")
        return out

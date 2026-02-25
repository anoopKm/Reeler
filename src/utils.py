"""Utility functions for the Reeler pipeline."""

import os
import sys
from PIL import ImageFont

# ── Terminal Colors ──────────────────────────────────────

BOLD = "\033[1m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
CYAN = "\033[96m"
DIM = "\033[2m"
RESET = "\033[0m"


def print_step(label, detail=""):
    """Print a pipeline step."""
    detail_str = f" {DIM}{detail}{RESET}" if detail else ""
    print(f"\n{CYAN}{BOLD}▶ {label}{RESET}{detail_str}")


def print_success(message):
    """Print a success message."""
    print(f"  {GREEN}✔ {message}{RESET}")


def print_warning(message):
    """Print a warning message."""
    print(f"  {YELLOW}⚠ {message}{RESET}")


def print_error(message):
    """Print an error message."""
    print(f"  {RED}✖ {message}{RESET}")


def print_banner():
    """Print the Reeler banner."""
    banner = f"""
{BOLD}{CYAN}╔══════════════════════════════════════╗
║          R E E L E R                ║
║   Zero-Cost Reel Automation         ║
╚══════════════════════════════════════╝{RESET}
"""
    print(banner)


# ── Font Loading ─────────────────────────────────────────

# Common font paths across operating systems
_FONT_PATHS = [
    # macOS
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Helvetica.ttc",
    "/Library/Fonts/Arial Bold.ttf",
    "/Library/Fonts/Arial.ttf",
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    # Windows
    "C:\\Windows\\Fonts\\arialbd.ttf",
    "C:\\Windows\\Fonts\\arial.ttf",
]


def load_font(size=48):
    """Load a system font with fallback to default."""
    for path in _FONT_PATHS:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    # Pillow's built-in default (small but works everywhere)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()

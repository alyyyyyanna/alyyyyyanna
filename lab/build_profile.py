"""Build the profile pictures from the files in content/.

Edit those files, then run this script again.
The daily workflow only refreshes the quote and the activity numbers.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import random
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "assets" / "fonts"
TZ = timezone(timedelta(hours=8))

CREAM = "#f7f1e6"
PINK = "#e7b4c4"
GOLD = "#e6c36a"
GOLD_DEEP = "#c4a15a"
PURPLE = "#7d6bb8"
INK = "#2c211c"
INK_SOFT = "#4a382e"
CARD = "#1a1230"
CARD_BAR = "#261848"
MUTED = "#c9bfd2"
DIM = "#8f86a0"
# GitHub's contribution levels, empty box first.
CONTRIBUTION_LEVELS = ("#29233d", "#745345", "#b67948", "#e5ab63", "#ffe4a8")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

STAR = (
    "M0 -10 L2.35 -3.09 L9.51 -3.09 L3.63 1.18 L5.88 8.09 "
    "L0 3.82 L-5.88 8.09 L-3.63 1.18 L-9.51 -3.09 L-2.35 -3.09 Z"
)
# Marks from Simple Icons (ISC), drawn small and in the page colors.
GITHUB_MARK = (
    "M12 0C5.37 0 0 5.37 0 12c0 5.3 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577"
    " 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61-.546-1.387-1.333-1.756"
    "-1.333-1.756-1.09-.745.083-.73.083-.73 1.205.085 1.84 1.237 1.84 1.237 1.07 1.834"
    " 2.807 1.304 3.492.997.108-.775.418-1.305.762-1.605-2.665-.3-5.466-1.332-5.466-5.93"
    " 0-1.31.468-2.38 1.236-3.22-.124-.303-.536-1.524.117-3.176 0 0 1.008-.322 3.3 1.23"
    ".957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.29-1.552 3.297-1.23"
    " 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.91 1.235 3.22 0 4.61-2.807"
    " 5.625-5.48 5.92.43.372.823 1.102.823 2.222 0 1.606-.015 2.896-.015 3.286 0 .322.216"
    ".694.825.576C20.565 21.796 24 17.3 24 12c0-6.63-5.37-12-12-12z"
)
FACEBOOK_MARK = (
    "M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125"
    " 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235"
    " 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385"
    "C19.612 23.027 24 18.062 24 12.073z"
)
LINKEDIN_MARK = (
    "M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136"
    " 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37"
    " 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063"
    " 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542"
    "C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0"
    " 22.222 0h.003z"
)


def xml(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


class Font:
    def __init__(self, path: Path):
        self.font = TTFont(path)
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.upem = self.font["head"].unitsPerEm

    def _glyph(self, char: str):
        name = self.cmap.get(ord(char))
        if name is None:
            return "", self.upem * 0.33
        pen = SVGPathPen(self.glyphs)
        self.glyphs[name].draw(pen)
        return pen.getCommands(), self.glyphs[name].width

    def measure(self, text: str, size: float, tracking: float = 0) -> float:
        scale = size / self.upem
        width = 0.0
        for index, char in enumerate(text):
            _, advance = self._glyph(char)
            width += advance * scale
            if index != len(text) - 1:
                width += tracking
        return width

    def draw(
        self,
        text: str,
        x: float,
        y: float,
        size: float,
        fill: str,
        anchor: str = "start",
        tracking: float = 0,
        opacity: float = 1,
    ) -> tuple[str, float]:
        width = self.measure(text, size, tracking)
        if anchor == "middle":
            x -= width / 2
        elif anchor == "end":
            x -= width
        scale = size / self.upem
        parts = []
        cursor = x
        for index, char in enumerate(text):
            commands, advance = self._glyph(char)
            if commands:
                parts.append(
                    f'<g transform="translate({cursor:.2f},{y:.2f}) scale({scale:.5f},{-scale:.5f})">'
                    f'<path d="{commands}" fill="{fill}"/></g>'
                )
            cursor += advance * scale
            if index != len(text) - 1:
                cursor += tracking
        alpha = "" if opacity == 1 else f' opacity="{opacity}"'
        return f"<g{alpha}>{''.join(parts)}</g>", width

    def line_rise(self, text: str, size: float) -> float:
        """Pixels from the baseline up to the middle of the short letters."""
        scale = size / self.upem
        glyf = self.font["glyf"]
        mids = []
        for char in text:
            name = self.cmap.get(ord(char))
            if not name:
                continue
            glyph = glyf[name]
            if glyph.numberOfContours == 0 or glyph.yMax >= self.upem * 0.5:
                continue
            mids.append((glyph.yMin + glyph.yMax) / 2 * scale)
        if not mids:
            return size * 0.3
        return sum(mids) / len(mids)


def wrap(font: Font, text: str, size: float, max_width: float, tracking: float = 0) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if font.measure(trial, size, tracking) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_lines(
    font: Font,
    lines: list[str],
    x: float,
    y: float,
    size: float,
    fill: str,
    leading: float,
    anchor: str = "start",
    tracking: float = 0,
) -> str:
    return "\n".join(
        font.draw(line, x, y + index * leading, size, fill, anchor, tracking)[0]
        for index, line in enumerate(lines)
    )


def save(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


def document(width: float, height: float, defs: str, body: str, title: str, desc: str, fade: bool = True, side: float = 0.075, vert: float = 0.045) -> str:
    fade_xml = ""
    mask = ""
    if fade:
        fade_xml = f'''
        <linearGradient id="fadeX" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stop-color="#000"/>
          <stop offset="{side}" stop-color="#fff"/>
          <stop offset="{1 - side}" stop-color="#fff"/>
          <stop offset="1" stop-color="#000"/>
        </linearGradient>
        <linearGradient id="fadeY" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#000"/>
          <stop offset="{vert}" stop-color="#fff"/>
          <stop offset="{1 - vert}" stop-color="#fff"/>
          <stop offset="1" stop-color="#000"/>
        </linearGradient>
        <mask id="fadeMX" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}">
          <rect width="{width}" height="{height}" fill="url(#fadeX)"/>
        </mask>
        <mask id="edgeFade" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}">
          <rect width="{width}" height="{height}" fill="url(#fadeY)" mask="url(#fadeMX)"/>
        </mask>'''
        mask = ' mask="url(#edgeFade)"'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="assetTitle assetDesc">
<title id="assetTitle">{xml(title)}</title>
<desc id="assetDesc">{xml(desc)}</desc>
<defs>{fade_xml}
{defs}
</defs>
<g{mask}>
{body}
</g>
</svg>
'''


def illustration(name: str, x: float, y: float, size: float) -> str:
    src = data_uri(ROOT / "assets" / "storybook" / f"{name}.png")
    return f'<image href="{src}" x="{x}" y="{y}" width="{size}" height="{size}" preserveAspectRatio="xMidYMid meet"/>'


def constellation(x: float, y: float, scale: float = 1) -> str:
    points = [(0, 31), (28, 6), (66, 19), (88, 0), (113, 36), (145, 24)]
    stars = "".join(
        f'<path transform="translate({a} {b}) rotate({i * 16}) scale({0.52 if i % 3 else 0.32})" d="{STAR}" fill="#ffe2a5"/>'
        for i, (a, b) in enumerate(points)
    )
    line = " ".join(f"{a},{b}" for a, b in points)
    return (f'<g transform="translate({x} {y}) scale({scale})">'
            f'<polyline points="{line}" stroke="#edca89" stroke-opacity=".6" fill="none" stroke-width=".9"/>{stars}</g>')


def night(width: float, height: float) -> str:
    return sky(width, height, width * .42)


def star_field(width: float, height: float, count: int, seed: int, margin: float = 24) -> str:
    rng = random.Random(seed)
    parts = []
    for _ in range(count):
        x = rng.uniform(margin, width - margin)
        y = rng.uniform(margin, height - margin)
        radius = rng.choice([0.7, 0.9, 1.15, 1.5, 2.1, 2.8])
        fill = rng.choice(["#fff6d8", "#fff6d8", "#f0d7a2", "#e7b4c4"])
        opacity = rng.uniform(0.28, 0.9)
        if radius > 1.8 and rng.random() < 0.7:
            duration = rng.choice([2.8, 3.6, 4.8, 5.6])
            begin = rng.uniform(0, 2.5)
            parts.append(
                f'<g transform="translate({x:.1f},{y:.1f}) scale({radius / 10:.3f})" fill="{fill}">'
                f'<animate attributeName="opacity" values="{opacity:.2f};1;{opacity:.2f}" dur="{duration}s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
                f'<path d="{STAR}"/></g>'
            )
        else:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.2f}" fill="{fill}" opacity="{opacity:.2f}"/>')
    return "\n".join(parts)


def gold_rule(x1: float, x2: float, y: float) -> str:
    mid = (x1 + x2) / 2
    dots = []
    cursor = x1 + 14
    while cursor < mid - 34:
        dots.append(f'<circle cx="{cursor:.1f}" cy="{y}" r="1.25" fill="{GOLD}"/>')
        cursor += 18
    cursor = mid + 34
    while cursor < x2 - 10:
        dots.append(f'<circle cx="{cursor:.1f}" cy="{y}" r="1.25" fill="{GOLD}"/>')
        cursor += 18
    return f'''
    <line x1="{x1}" y1="{y}" x2="{mid - 26}" y2="{y}" stroke="{GOLD}" stroke-width="1.35"/>
    <line x1="{mid + 26}" y1="{y}" x2="{x2}" y2="{y}" stroke="{GOLD}" stroke-width="1.35"/>
    <g fill="{GOLD}" transform="translate({mid},{y})">
      <path d="M-16 0 L-11 -3.4 L-6 0 L-11 3.4 Z"/>
      <path d="M0 -6.5 L4.6 0 L0 6.5 L-4.6 0 Z"/>
      <path d="M16 0 L11 -3.4 L6 0 L11 3.4 Z"/>
    </g>
    {''.join(dots)}
    '''


def yellow_star(x: float, y: float, scale: float = 2.5) -> str:
    return (
        f'<g transform="translate({x},{y}) scale({scale})">'
        f'<g><animateTransform attributeName="transform" type="scale" values="1;1.08;1" dur="3.8s" repeatCount="indefinite"/>'
        f'<path d="{STAR}" fill="#f3d295" stroke="#ad7040" stroke-width="0.45" stroke-linejoin="round"/>'
        f"</g></g>"
    )


def data_uri(path: Path) -> str:
    raw = path.read_bytes()
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def inline_svg(path: Path, prefix: str, x: float, y: float, width: float, height: float) -> str:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"<\?xml[^>]*\?>", "", text)
    match = re.search(r"<svg\b([^>]*)>(.*)</svg>\s*$", text, re.S)
    if not match:
        raise ValueError(f"Could not read {path}")
    attrs, inner = match.group(1), match.group(2)
    viewbox = re.search(r'viewBox="([^"]+)"', attrs)
    box = viewbox.group(1) if viewbox else f"0 0 {width} {height}"
    inner = re.sub(r'\bid="([^"]+)"', lambda item: f'id="{prefix}{item.group(1)}"', inner)
    inner = re.sub(r"url\(#([^)]+)\)", lambda item: f"url(#{prefix}{item.group(1)})", inner)
    inner = re.sub(r'href="#([^"]+)"', lambda item: f'href="#{prefix}{item.group(1)}"', inner)
    inner = re.sub(r'xlink:href="#([^"]+)"', lambda item: f'xlink:href="#{prefix}{item.group(1)}"', inner)
    return (
        f'<svg x="{x}" y="{y}" width="{width}" height="{height}" viewBox="{box}" overflow="visible">'
        f"{inner}</svg>"
    )


def load_fonts() -> tuple[Font, Font, Font]:
    return (
        Font(FONT_DIR / "GreatVibes.ttf"),
        Font(FONT_DIR / "Cormorant.ttf"),
        Font(FONT_DIR / "CormorantItalic.ttf"),
    )


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def shown_quote(line: str) -> str:
    """The words on the picture. Credits after an em dash are left off."""
    text = line.strip()
    for mark in (" — ", " – "):
        if mark in text:
            text = text.split(mark, 1)[0].rstrip()
    return text


def quotes() -> list[str]:
    lines = []
    for line in (ROOT / "content" / "quotes.txt").read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            lines.append(shown_quote(stripped))
    return lines or ["quotes that change every day"]


def today() -> datetime:
    return datetime.now(TZ)


def quote_for(day: datetime | None = None) -> str:
    items = quotes()
    current = day or today()
    return items[current.date().toordinal() % len(items)]


def digits(value) -> str:
    number = int(value or 0)
    return f"{number:04d}" if number < 10000 else str(number)


def fetch_json(url: str, timeout: int = 20):
    request = urllib.request.Request(url, headers={"User-Agent": "alyyyyyanna-profile"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def refresh_stats(stats: dict, advance_counter: bool = True) -> dict:
    username = (stats.get("github_username") or "").strip()
    if username:
        try:
            payload = fetch_json(f"https://github-contributions-api.jogruber.de/v4/{username}")
            by_date = {item["date"]: item["count"] for item in payload.get("contributions", [])}
            current = today().date()
            year_total = payload.get("total", {}).get(str(current.year))
            if year_total is None:
                year_total = sum(count for day, count in by_date.items() if day <= current.isoformat())
            stats["github_contributions"] = year_total
            cursor = today().date()
            if by_date.get(cursor.isoformat(), 0) == 0:
                cursor -= timedelta(days=1)
            streak = 0
            while by_date.get(cursor.isoformat(), 0) > 0:
                streak += 1
                cursor -= timedelta(days=1)
            stats["github_streak"] = streak
            stats["github_calendar"] = [
                {
                    "date": item["date"],
                    "count": item.get("count", 0),
                    "level": item.get("level", 0),
                }
                for item in payload.get("contributions", [])
                if "date" in item
            ]
            print(f"github {username}: {stats['github_contributions']} this year, streak {streak}")
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as error:
            print(f"github stats stayed as they were ({error})")

    leetcode = (stats.get("leetcode_username") or "").strip()
    if leetcode:
        solved = None
        for url in (
            f"https://alfa-leetcode-api.onrender.com/{leetcode}/solved",
            f"https://leetcode-stats-api.herokuapp.com/{leetcode}",
        ):
            try:
                payload = fetch_json(url)
                solved = payload.get("solvedProblem") or payload.get("totalSolved")
                if solved is None and isinstance(payload.get("solved"), dict):
                    solved = payload["solved"].get("solvedProblem")
                easy = payload.get("easySolved")
                medium = payload.get("mediumSolved")
                hard = payload.get("hardSolved")
                if isinstance(payload.get("solved"), dict):
                    easy = easy or payload["solved"].get("easy")
                    medium = medium or payload["solved"].get("medium")
                    hard = hard or payload["solved"].get("hard")
                if solved is not None:
                    stats["leetcode_solved"] = solved
                    stats["leetcode_easy"] = easy or 0
                    stats["leetcode_medium"] = medium or 0
                    stats["leetcode_hard"] = hard or 0
                    print(f"leetcode {leetcode}: {solved}")
                    break
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as error:
                print(f"leetcode lookup missed {url} ({error})")
        if solved is None:
            print("leetcode number left unchanged")

    duolingo = (stats.get("duolingo_username") or "").strip()
    if duolingo:
        try:
            request = urllib.request.Request(
                f"https://www.duolingo.com/2017-06-30/users?username={duolingo}",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
            user = payload["users"][0]
            stats["duolingo_streak"] = user.get("streak", 0)
            print(f"duolingo {duolingo}: streak {stats['duolingo_streak']}")
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as error:
            print(f"duolingo stayed on the counting number ({error})")
            stats["duolingo_streak"] = None

    if advance_counter and not duolingo:
        current = today().date()
        last = datetime.fromisoformat(stats.get("counting_number_as_of") or current.isoformat()).date()
        elapsed = (current - last).days
        if elapsed > 0:
            stats["counting_number"] = int(stats.get("counting_number") or 0) + elapsed
            stats["counting_number_as_of"] = current.isoformat()
            print(f"counting number is now {stats['counting_number']}")
    return stats


def portrait_frame(cx: float, cy: float, rx: float, ry: float) -> str:
    return f"""
    <linearGradient id="brass" x2=".7" y2="1">
      <stop stop-color="#8a5530"/><stop offset=".24" stop-color="#ffe3a2"/>
      <stop offset=".52" stop-color="#ac7142"/><stop offset=".78" stop-color="#f6ca85"/>
      <stop offset="1" stop-color="#995d32"/>
    </linearGradient>
    <g transform="translate({cx} {cy})" fill="none" stroke="url(#brass)">
      <ellipse rx="{rx-12}" ry="{ry-14}" stroke-width="5"/>
      <ellipse rx="{rx-6}" ry="{ry-8}" stroke-width="1.4"/>
      <ellipse rx="{rx-2}" ry="{ry-4}" stroke-width="2.5" stroke-dasharray=".6 5" stroke-linecap="round"/>
      <ellipse rx="{rx+5}" ry="{ry+3}" stroke-width="1"/>
      <ellipse rx="122" ry="103" transform="rotate(-28)" stroke-dasharray="4 6" stroke="#e7b974" opacity=".8"/>
      <circle r="3" fill="#fff2c8" stroke="none" transform="rotate(-28)">
        <animateMotion path="M122 0 A122 103 0 1 1 -122 0 A122 103 0 1 1 122 0" dur="25s" repeatCount="indefinite"/>
      </circle>
    </g>
    {yellow_star(cx + 74, cy - 78, 1.6)}
    {constellation(cx-146, cy-92, .48)}
    {constellation(cx+76, cy+70, .44)}
    {illustration("rose", cx-108, cy+28, 82)}
    """


def panel(width: float, height: float, body: str, title: str, desc: str, fade_left: bool, fade_right: bool) -> str:
    """One half of the header. The shared edge stays solid so the two halves read as one sky."""
    left = "#000" if fade_left else "#fff"
    right = "#000" if fade_right else "#fff"
    side = 0.08
    vert = 0.05
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="assetTitle assetDesc">
<title id="assetTitle">{xml(title)}</title>
<desc id="assetDesc">{xml(desc)}</desc>
<defs>
  <linearGradient id="fadeX" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{left}"/>
    <stop offset="{side}" stop-color="#fff"/>
    <stop offset="{1 - side}" stop-color="#fff"/>
    <stop offset="1" stop-color="{right}"/>
  </linearGradient>
  <linearGradient id="fadeY" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#000"/>
    <stop offset="{vert}" stop-color="#fff"/>
    <stop offset="{1 - vert}" stop-color="#fff"/>
    <stop offset="1" stop-color="#000"/>
  </linearGradient>
  <mask id="fadeMX" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}">
    <rect width="{width}" height="{height}" fill="url(#fadeX)"/>
  </mask>
  <mask id="edgeFade" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}">
    <rect width="{width}" height="{height}" fill="url(#fadeY)" mask="url(#fadeMX)"/>
  </mask>
</defs>
<g mask="url(#edgeFade)">
{body}
</g>
</svg>
'''


def sky(width: float, height: float, glow_x: float) -> str:
    return f'''
    <rect width="{width}" height="{height}" fill="#090712"/>
    <radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{glow_x}" cy="{height * 0.28:.1f}" r="{max(width, height) * 0.95:.1f}">
      <stop offset="0%" stop-color="#2b2041"/>
      <stop offset="48%" stop-color="#17142b"/>
      <stop offset="100%" stop-color="#090712"/>
    </radialGradient>
    <rect width="{width}" height="{height}" fill="url(#glow)"/>
    '''


def drifting_stars(width: float, height: float, count: int, seed: int) -> str:
    return f'''
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0; 8 -12; 0 0" dur="14s" repeatCount="indefinite"/>
      {star_field(width, height, count, seed, margin=28)}
    </g>'''


def build_portrait_panel(*, artwork_only: bool = False) -> str:
    width, height = 340, 300
    cx, cy, rx, ry = 170, 150, 88, 109
    portrait = ROOT / "assets" / "storybook" / "star-portrait.png"
    photo = ""
    if portrait.exists():
        photo = f'''
        <clipPath id="portraitClip">
          <ellipse cx="{cx}" cy="{cy}" rx="{rx - 12}" ry="{ry - 14}"/>
        </clipPath>
        <filter id="starlight" color-interpolation-filters="sRGB">
          <feColorMatrix values="3.5 0 0 0 -.03  2.4 1 0 0 -.03  1.6 0 1 0 -.02  0 0 0 1 0"/>
        </filter>
        <image filter="url(#starlight)" href="{data_uri(portrait)}" x="{cx - rx + 6}" y="{cy - ry + 4}" width="{(rx - 6) * 2}" height="{(ry - 4) * 2}"
          preserveAspectRatio="xMidYMid slice" clip-path="url(#portraitClip)"/>
        '''
    body = f'''
    {"" if artwork_only else sky(width, height, 170)}
    {star_field(width, height, 16, 21, margin=18)}
    {drifting_stars(width, height, 5, 30)}

    {photo}
    {portrait_frame(cx, cy, rx, ry)}
    '''
    if artwork_only:
        return body
    return panel(width, height, body, "Star portrait", "A portrait made of stars in a gold oval frame.", True, False)


def build_words_panel(profile: dict, script: Font, italic: Font, *, combined: bool = False) -> str:
    width, height = 580, 426
    name = profile["name"]
    name_size = 52
    while script.measure(name, name_size, tracking=-0.6) > 500 and name_size > 32:
        name_size -= 1
    name_x, name_y = width / 2, 76
    name_width = script.measure(name, name_size, tracking=-0.6)
    rule_y = name_y + 20
    studies = profile.get("studies", "")
    bio_size, leading = 20, 25
    bio_lines = wrap(italic, profile["bio"], bio_size, 494)
    bio_y = rule_y + (66 if studies else 40)
    note = wrap(italic, profile.get("reflection", ""), 18, 396 if combined else 333)
    split = max(288, bio_y + len(bio_lines) * leading)
    note_y = split + 21 if combined else max(294, bio_y + len(bio_lines) * leading + 12)
    height = split + max(134, len(note)*22 + 49) if combined else max(height, note_y + max(130, len(note)*22 + 44))
    scene = f"""
    <g transform="translate(0 {height-60})">
      {star_field(width, 60, 12, 8, margin=10) if not combined else ""}
      {drifting_stars(width, 60, 3, 14) if not combined else ""}
    </g>
    <g transform="translate(0 {height-426})">
      <path d="M12 404 Q142 361 319 417" stroke="#dabc88" opacity=".65" fill="none"/>
      {illustration("fox", 50, 302, 88) if combined else illustration("fox", 50, 276, 114)}
      {illustration("moon", 486, 366, 44) if combined else illustration("moon", 483, 347, 65)}
      {constellation(310, 387, .61)}
    </g>
    {draw_lines(italic, note, 145 if combined else 185, note_y, 18, "#e7c7c4", 22)}
    """
    twinkles = []
    for sx, sy, scale, begin in (
        (name_x - name_width / 2 - 16, name_y - 28, 0.42, 0.2),
        (name_x + name_width / 2 + 14, name_y - 22, 0.5, 1.1),
        (name_x - 20, name_y - 48, 0.32, 1.7),
    ):
        twinkles.append(
            f'<g transform="translate({sx:.1f},{sy:.1f}) scale({scale})">'
            f'<g>'
            f'<animate attributeName="opacity" values="0.25;1;0.25" dur="3.2s" begin="{begin}s" repeatCount="indefinite"/>'
            f'<path d="{STAR}" fill="{GOLD}"/>'
            f"</g></g>"
        )
    body = f'''
    {"" if combined else sky(width, height, 120)}
    {"" if combined else scene}
    {''.join(twinkles)}
    {script.draw(name, name_x, name_y, name_size, CREAM, "middle", tracking=-0.6)[0]}
    {gold_rule(70, width - 70, rule_y)}
    {italic.draw(studies, name_x, rule_y + 31, 20, GOLD, "middle")[0]}
    {draw_lines(italic, bio_lines, name_x, bio_y, bio_size, "#f2dfcf", leading, "middle")}
    '''
    if combined:
        # One shared sky, with independent clickable slices below the portrait.
        width += 340
        folder = ROOT / "assets/profile"
        def tile(x, y, w, h, art, title, overlay=""):
            content = sky(width, height, 330) + art
            svg = panel(width, height, content, title, title, True, True)
            if overlay:
                svg = svg.rsplit("</svg>", 1)[0] + overlay + "</svg>"
            svg = svg.replace(f'width="{width}" height="{height}" viewBox="0 0 {width} {height}"',
                              f'width="{w}" height="{h}" viewBox="{x} {y} {w} {h}"', 1)
            return "\n".join(line.rstrip() for line in svg.splitlines()) + "\n"

        x = 0
        for item, percent in link_tiles(profile):
            slug = link_slug(item["name"])
            w = round(width * percent / 100, 2)
            group = inline_svg(folder / "icons" / f"{slug}.svg", slug, 0, 0, 30, 30)
            group += inline_svg(folder / "icons" / f"{slug}-label.svg", slug+"Label", 26, 0, w-28, 30)
            links = f'<g transform="translate({x+12} {split+26}) scale(.92)">{group}</g>'
            art = gold_rule(52, 288, height-36)
            save(folder / f"social-{slug}.svg", tile(x, split, w, height-split, art, item["name"], links))
            x = round(x+w, 2)
        art = f'<g transform="translate(340 0)">{scene}</g>'
        save(folder / "reflection.svg", tile(x, split, width-x, height-split, art, profile.get("reflection", "")))
        art = (f'<g transform="translate(170 {split/2+5}) scale(1.06) translate(-170 -150)">'
               + build_portrait_panel(artwork_only=True)
               + f'</g><g transform="translate(340 0)">{body}</g>')
        return tile(0, 0, width, split, art, name)
    return panel(
        width,
        height,
        chr(10).join(line.rstrip() for line in body.splitlines()),
        name,
        profile_text(profile),
        combined,
        True,
    )


def icon_badge(path: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64" role="img">
  <radialGradient id="ink" cx="35%" cy="20%" r="80%">
    <stop stop-color="#765439"/><stop offset="1" stop-color="#211733"/>
  </radialGradient>
  <circle cx="32" cy="32" r="26" fill="url(#ink)" stroke="#eaca8f" stroke-width="1.6"/>
  <ellipse cx="32" cy="32" rx="31" ry="21" transform="rotate(-36 32 32)" stroke="#ebc68a" fill="none" stroke-dasharray="2 4"/>
  <path d="{STAR}" fill="#fed88b" transform="translate(52 10) scale(.74)"/>
  <g transform="translate(17,17) scale(1.25)" fill="#fff0ca">
    <path d="{path}"/>
  </g>
</svg>
'''


def write_social_icons() -> None:
    folder = ROOT / "assets" / "profile" / "icons"
    marks = {"facebook": FACEBOOK_MARK, "github": GITHUB_MARK, "linkedin": LINKEDIN_MARK}
    for name, path in marks.items():
        save(folder / f"{name}.svg", icon_badge(path))


def link_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def social_links(profile: dict) -> list[dict]:
    found = profile.get("links")
    if found:
        return list(found)
    return [
        {"name": "Facebook", "label": "[link]", "url": "https://facebook.com/your-account"},
        {"name": "GitHub", "label": "[link]", "url": "https://github.com/alyyyyyanna"},
        {"name": "LinkedIn", "label": "[link]", "url": "https://www.linkedin.com/in/your-account"},
    ]


def label_svg(serif: Font, label: str) -> str:
    size = 18
    text_width = serif.measure(label, size, tracking=0.2)
    gap = 8
    pill = text_width + 22
    width = gap + pill
    height = 32
    text = serif.draw(label, gap + 11, 22.5, size, CREAM, tracking=0.2)[0]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height}" viewBox="0 0 {width:.2f} {height}" role="img">

  {text}
</svg>
'''


def write_link_labels(profile: dict, serif: Font) -> None:
    folder = ROOT / "assets" / "profile" / "icons"
    for item in social_links(profile):
        label = item.get("label") or "[link]"
        save(folder / f"{link_slug(item['name'])}-label.svg", label_svg(serif, label))


def link_tiles(profile: dict):
    links = social_links(profile)
    widths = [13, 11, 13] if len(links) == 3 else [
        37 * (i + 1) // len(links) - 37 * i // len(links) for i in range(len(links))
    ]
    return zip(links, widths)


def link_rows(profile: dict) -> str:
    rows = []
    for item, percent in link_tiles(profile):
        slug = link_slug(item["name"])
        url = (item.get("url") or "").strip() or "https://example.com/your-account"
        label = item.get("label") or item["name"]
        rows.append(
            f'<a href="{xml(url)}"><img align="top" src="assets/profile/social-{slug}.svg" '
            f'width="{percent}%" alt="{xml(label)}"></a>'
        )
    return "".join(rows)


def profile_text(profile: dict) -> str:
    return " ".join(part for part in (
        profile["name"] + ".", profile.get("studies", "").rstrip(".") + "." if profile.get("studies") else "",
        profile["bio"], profile.get("reflection", ""),
    ) if part)


def header_block(profile: dict) -> str:
    words = profile_text(profile)
    version = stamp((ROOT / "assets/profile/profile-header.svg").read_text(encoding="utf-8"))
    return f'''<p align="left">
<img src="assets/profile/profile-header.svg?v={version}" alt="{xml(words)}" align="top" width="100%">{link_rows(profile)}<img align="top" src="assets/profile/reflection.svg" alt="" width="63%">
</p>'''


def build_tagline(profile: dict, script: Font, italic: Font) -> str:
    width, height = 920, 220
    line_size = 58
    while script.measure(profile["tagline_line_1"], line_size, -0.4) > 500 and line_size > 36:
        line_size -= 1
    body = f'''
    {night(width, height)}
    {star_field(width, height, 16, 3)}
    {script.draw(profile["tagline_line_1"], 48, 92, line_size, CREAM, tracking=-0.5)[0]}
    {script.draw(profile["tagline_line_2"], 48, 162, line_size + 4, CREAM, tracking=-0.5)[0]}
    {illustration("book", 700, 18, 180)}
    <path d="M385 95 C510 -5 601 146 649 77 C671 44 609 45 627 76 S697 118 744 96" stroke="#e2b879" stroke-width="1.5" fill="none" stroke-dasharray="4 7">
      <animate attributeName="stroke-dashoffset" from="0" to="-44" dur="8s" repeatCount="indefinite"/>
    </path>
    {constellation(473, 30, .7)}
    {italic.draw(profile["welcome_line_1"], 687, 150, 18, "#eddbc2", "end")[0]}
    {italic.draw(profile["welcome_line_2"], 687, 176, 21, GOLD, "end")[0]}
    '''
    return document(width, height, "", body, profile["tagline_line_1"] + " " + profile["tagline_line_2"], "The line under the scroll.")


def stack_icons() -> list[Path]:
    folder = ROOT / "assets" / "stacks"
    found = []
    for path in sorted(folder.iterdir() if folder.exists() else []):
        if path.suffix.lower() in {".svg", ".png", ".jpg", ".jpeg", ".webp"} and not path.name.startswith("."):
            found.append(path)
    return found


def place_icon(path: Path, index: int, x: float, y: float, size: float = 46) -> str:
    if path.suffix.lower() == ".svg":
        return inline_svg(path, f"stack{index}", x - size / 2, y - size / 2, size, size)
    return (
        f'<image href="{data_uri(path)}" x="{x - size / 2}" y="{y - size / 2}" '
        f'width="{size}" height="{size}" preserveAspectRatio="xMidYMid meet"/>'
    )


def stack_label(path: Path) -> str:
    stem = re.sub(r"^\d+-", "", path.stem)
    return {
        "cplusplus": "c++",
        "javascript": "js",
        "typescript": "ts",
        "html": "html",
    }.get(stem, stem)


def build_stack(script: Font, serif: Font) -> str:
    icons = stack_icons()
    per_row = 6
    size = 36
    gap_x = 132
    gap_y = 113
    rows = math.ceil(len(icons) / per_row) if icons else 0
    width = 920
    top = 96
    # Quiet sky above and below the marks, so the two rules still frame them.
    content_h = (rows - 1) * gap_y + size if rows else 0
    quiet = 58
    field = quiet + content_h + quiet if rows else 250
    height = top + field + 96
    bottom_rule = height - 96
    band_mid = (top + bottom_rule) / 2
    first_y = band_mid - content_h / 2 + size / 2 if rows else band_mid
    placed = []
    for index, path in enumerate(icons):
        row = index // per_row
        col = index % per_row
        count_in_row = min(per_row, len(icons) - row * per_row)
        row_width = (count_in_row - 1) * gap_x
        start_x = width / 2 - row_width / 2
        x = start_x + col * gap_x
        y = first_y + row * gap_y
        angle = -22 if index % 2 == 0 else 22
        placed.append(f"""
        <g transform="translate({x} {y})">
          <circle r="32" fill="url(#medallion)" stroke="#ddb683" stroke-width=".9"/>
          <ellipse rx="43" ry="17" transform="rotate({angle})" stroke="#e0bf81" stroke-dasharray="2 5" fill="none" opacity=".7"/>
          <path d="{STAR}" fill="#f7d694" transform="rotate({angle}) translate(42 0) scale(.45)"/>
        </g>""")
        placed.append(f'<g filter="url(#patina)">{place_icon(path, index, x, y, size)}</g>')
        placed.append(serif.draw(stack_label(path), x, y + 54, 17, "#f3dfc5", "middle")[0])
    word = "stack"
    word_size = 34
    word_width = script.measure(word, word_size, tracking=-0.4)
    # The short letters' middle lands on the same line as the star.
    word_drop = script.line_rise(word, word_size)
    left_star_x = 78
    right_star_x = width - 78
    left_word_x = left_star_x + 40
    right_word_x = right_star_x - 40 - word_width
    drifting = f'''
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0; 10 -14; 0 0" dur="12s" repeatCount="indefinite"/>
      {star_field(width, height, 8, 11, margin=80)}
    </g>'''
    body = f'''
    {night(width, height)}
    <radialGradient id="medallion" cx="35%" cy="18%" r="86%">
      <stop stop-color="#524058"/><stop offset="1" stop-color="#151124"/>
    </radialGradient>
    <filter id="patina" color-interpolation-filters="sRGB">
      <feColorMatrix type="saturate" values=".64"/>
      <feColorMatrix values="1 0 0 0 .12  0 .96 0 0 .11  0 0 .88 0 .09  0 0 0 1 0"/>
    </filter>
    {star_field(width, height, 42 + rows * 4, 5)}
    {drifting}
    {yellow_star(left_star_x, top, 1.65)}
    {script.draw(word, left_word_x, top + word_drop, word_size, CREAM, tracking=-0.4)[0]}
    {gold_rule(left_word_x + word_width + 18, width - 36, top)}
    {''.join(placed).strip()}
    {gold_rule(36, right_word_x - 18, bottom_rule)}
    {script.draw(word, right_word_x, bottom_rule + word_drop, word_size, CREAM, tracking=-0.4)[0]}
    {yellow_star(right_star_x, bottom_rule, 1.65)}
    '''
    return document(width, height, "", body, "stack", "A star field for stack icons. Drop files in assets/stacks and rebuild.")


def build_projects_label(script: Font) -> str:
    width, height = 920, 168
    size = 68
    word = "projects"
    drifting = f'''
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0; 16 -8; 0 0" dur="11s" repeatCount="indefinite"/>
      {star_field(width, height, 14, 21, margin=30)}
    </g>
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0; -12 10; 0 0" dur="15s" repeatCount="indefinite"/>
      {star_field(width, height, 10, 27, margin=40)}
    </g>'''
    body = f'''
    {night(width, height)}
    {star_field(width, height, 22, 9)}
    {drifting}
    {illustration("rose", 34, 20, 122)}
    {script.draw(word, 170, 108, size, CREAM, tracking=-0.4)[0]}
    {gold_rule(404, 735, 85)}
    {constellation(758, 62, .8)}
    '''
    return document(width, height, "", body, "projects", "The projects label.")


def leet_bar(x: float, y: float, width: float, stats: dict) -> str:
    easy = stats.get("leetcode_easy")
    medium = stats.get("leetcode_medium")
    hard = stats.get("leetcode_hard")
    if easy is None and medium is None and hard is None:
        parts = (0.34, 0.40, 0.26)
    else:
        total = max((easy or 0) + (medium or 0) + (hard or 0), 1)
        parts = ((easy or 0) / total, (medium or 0) / total, (hard or 0) / total)
    colors = ("#99b798", "#eac083", "#c97e76")
    cursor = x
    shapes = []
    for fraction, color in zip(parts, colors):
        segment = max(width * fraction - 3, 2)
        shapes.append(f'<rect x="{cursor:.1f}" y="{y}" width="{segment:.1f}" height="7" rx="3" fill="{color}"/>')
        cursor += segment + 3
    return "\n".join(shapes)


def build_card(project: dict, serif: Font, italic: Font) -> str:
    side = project.get("imageSide", "left")
    badge = (project.get("badge") or "").strip()
    title = project["title"]
    description = project.get("description") or ""
    detail = project.get("detail") or ""
    tags = project.get("tags") or []
    text_x = 214 if side == "left" else 54
    text_width = 650
    title_size = 34
    while serif.measure(title, title_size) > text_width - 135 and title_size > 18:
        title_size -= 1
    desc_lines = wrap(serif, description, 21, text_width)
    detail_lines = wrap(italic, detail, 19, text_width) if detail else []
    desc_svg = draw_lines(serif, desc_lines, text_x, 92, 21, "#e2dbea", 25)
    cursor_y = 92 + 25 * len(desc_lines) + 7
    detail_svg = draw_lines(italic, detail_lines, text_x, cursor_y, 19, PINK, 23)
    bar_y = max(175, cursor_y + 23 * len(detail_lines) + 4)
    card_h = bar_y + 46
    height = card_h + 20
    width = 920
    planet_size = 150
    planet_x = 40 if side == "left" else 730
    planet_y = (bar_y + 8 - planet_size) / 2
    glow_cx = planet_x + planet_size / 2
    glow_cy = planet_y + planet_size / 2
    badge_svg = ""
    if badge:
        badge_size = 13
        badge_w = serif.measure(badge, badge_size, tracking=1.6) + 18
        badge_x = text_x + text_width - badge_w
        badge_svg = f'''
        <rect x="{badge_x}" y="36" width="{badge_w}" height="20" rx="10" fill="none" stroke="{PINK}" stroke-width="1"/>
        {serif.draw(badge, badge_x + 9, 50, badge_size, PINK, tracking=1.6)[0]}
        '''
    tag_svg = []
    tag_cursor = 52
    for tag in tags:
        tag_svg.append(
            f'<g transform="translate({tag_cursor + 7},{bar_y + 24}) scale(0.62)">'
            f'<path d="{STAR}" fill="{GOLD}"/></g>'
        )
        drawn, tag_width = serif.draw(tag, tag_cursor + 22, bar_y + 29, 17, GOLD)
        tag_svg.append(drawn)
        tag_cursor += 22 + tag_width + 16
    image = ROOT / project["image"]
    if image.suffix.lower() == ".png":
        picture = (
            f'<image href="{data_uri(image)}" x="{planet_x}" y="{planet_y}" '
            f'width="{planet_size}" height="{planet_size}" preserveAspectRatio="xMidYMid meet"/>'
        )
    else:
        picture = inline_svg(image, project["id"].replace("-", "") + "p", planet_x, planet_y, planet_size, planet_size)
    action = serif.draw(project["action"], 838, bar_y + 29, 18, CREAM, "end")[0]
    # Standalone SVG scenes include their own orbit.
    orbit = "" if image.suffix.lower() == ".svg" else f'''
    <g transform="translate({glow_cx} {glow_cy + 22}) rotate(-14)">
      <ellipse rx="78" ry="24" fill="none" stroke="{GOLD}" stroke-dasharray="2 7" opacity=".5"/>
      <circle r="2" fill="#fff6d8">
        <animateMotion path="M78 0 A78 24 0 1 1 -78 0 A78 24 0 1 1 78 0" dur="16s" repeatCount="indefinite"/>
      </circle>
    </g>'''
    body = f'''
    <clipPath id="cardClip"><rect x="16" y="8" width="888" height="{card_h}" rx="22"/></clipPath>
    <g clip-path="url(#cardClip)">
      <rect x="16" y="8" width="888" height="{card_h}" fill="{CARD}"/>
      <rect x="16" y="{bar_y}" width="888" height="{card_h - (bar_y - 8)}" fill="{CARD_BAR}"/>
      {orbit}
      {picture}
    </g>
    <rect x="16" y="8" width="888" height="{card_h}" rx="22" fill="none" stroke="#f0d7a2" stroke-opacity="0.28" stroke-width="1.2"/>
    {serif.draw(title, text_x, 59, title_size, CREAM)[0]}
    {badge_svg}
    {desc_svg}
    {detail_svg}
    {''.join(tag_svg)}
    {action}
    <path d="M850 {bar_y + 29} l10 -10 m-9 0 h9 v9" fill="none" stroke="{GOLD}" stroke-width="1.8"/>
    '''
    return document(
        width,
        height,
        "",
        body,
        title,
        description,
        fade=True,
        side=0.028,
        vert=0.04,
    )


def github_mark(x: float, y: float, size: float) -> str:
    return (
        f'<g transform="translate({x},{y}) scale({size / 24})">'
        f'<circle cx="12" cy="12" r="12" fill="#ffe7bd"/>'
        f'<path d="{GITHUB_MARK}" fill="#16141f" transform="translate(2.6,2.6) scale(0.78)"/>'
        f"</g>"
    )


def leetcode_mark(x: float, y: float, size: float) -> str:
    return f'''
    <g transform="translate({x},{y}) scale({size / 36})">
      <path d="M22 2 L8 16 L22 30" fill="none" stroke="#efbc75" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M16 30 H32" fill="none" stroke="#b8b8b8" stroke-width="5" stroke-linecap="round"/>
    </g>'''


def duo_mark(x: float, y: float, size: float) -> str:
    return f'''
    <g transform="translate({x},{y})">
      <rect width="{size}" height="{size}" rx="{size * 0.22}" fill="#708458"/>
      <circle cx="{size * 0.38}" cy="{size * 0.42}" r="{size * 0.16}" fill="#fff"/>
      <circle cx="{size * 0.66}" cy="{size * 0.42}" r="{size * 0.16}" fill="#fff"/>
      <circle cx="{size * 0.4}" cy="{size * 0.44}" r="{size * 0.06}" fill="#3c2a12"/>
      <circle cx="{size * 0.68}" cy="{size * 0.44}" r="{size * 0.06}" fill="#3c2a12"/>
      <path d="M{size * 0.42} {size * 0.62} L{size * 0.62} {size * 0.6} L{size * 0.5} {size * 0.74} Z" fill="#ffb100"/>
    </g>'''


def activity_number(stats: dict) -> int:
    if (stats.get("duolingo_username") or "").strip() and stats.get("duolingo_streak") is not None:
        return int(stats["duolingo_streak"])
    return int(stats.get("counting_number") or 0)


def contribution_grid(stats: dict, x: float, y: float, serif: Font) -> str:
    """Fifty-three weeks of GitHub's day boxes. Columns are weeks, rows are Sunday to Saturday."""
    calendar = {item["date"]: item for item in stats.get("github_calendar") or []}
    end = today().date()
    days_since_sunday = (end.weekday() + 1) % 7
    start = end - timedelta(days=days_since_sunday + 52 * 7)
    cell, gap = 8.0, 2.2
    step = cell + gap
    parts = []
    for week in range(53):
        week_start = start + timedelta(days=week * 7)
        for row in range(7):
            day = week_start + timedelta(days=row)
            if day > end:
                continue
            if day.day == 1:
                parts.append(serif.draw(MONTHS[day.month - 1], x + week * step, y - 2, 10, DIM)[0])
            item = calendar.get(day.isoformat(), {})
            count = int(item.get("count") or 0)
            level = int(item.get("level") or 0)
            if level == 0 and count:
                level = 1 if count < 3 else 2 if count < 6 else 3 if count < 10 else 4
            level = max(0, min(4, level))
            parts.append(
                f'<rect x="{x + week * step:.2f}" y="{y + 4 + row * step:.2f}" '
                f'width="{cell}" height="{cell}" rx="1.6" fill="{CONTRIBUTION_LEVELS[level]}"/>'
            )
    return "\n".join(parts)


def build_activity(stats: dict, script: Font, serif: Font, italic: Font) -> str:
    width, height = 620, 560
    body = f'''
    {night(width, height)}
    {star_field(width, height, 18, 13, margin=16)}
    {illustration("fox", 12, 5, 108)}
    {constellation(414, 47, .95)}
    {script.draw("activity", 128, 78, 42, CREAM, tracking=-0.3)[0]}
    {github_mark(24, 148, 40)}
    {italic.draw("contributions", 78, 162, 16, PINK)[0]}
    {serif.draw(digits(stats.get("github_contributions")), 78, 208, 32, CREAM, tracking=1.2)[0]}
    {italic.draw("streak", 78, 234, 15, GOLD)[0]}
    {serif.draw(digits(stats.get("github_streak")), 132, 234, 15, GOLD, tracking=0.8)[0]}
    {leetcode_mark(330, 146, 40)}
    {italic.draw("problems solved", 380, 162, 16, PINK)[0]}
    {serif.draw(digits(stats.get("leetcode_solved")), 380, 208, 32, CREAM, tracking=1.2)[0]}
    {leet_bar(380, 224, 170, stats)}
    {duo_mark(24, 292, 42)}
    {serif.draw(digits(activity_number(stats)), 80, 328, 32, CREAM, tracking=1.2)[0]}
    {italic.draw("streak", 80, 356, 15, GOLD)[0]}
    {contribution_grid(stats, 32, 400, serif)}
    '''
    return document(width, height, "", body, "activity", "GitHub, LeetCode, and the counting streak.", side=0.02, vert=0.02)


def quote_corners(width: float, height: float) -> str:
    inset = 28
    arm = 46
    corners = [
        (inset, inset, 1, 1),
        (width - inset, inset, -1, 1),
        (inset, height - inset, 1, -1),
        (width - inset, height - inset, -1, -1),
    ]
    parts = []
    for x, y, sx, sy in corners:
        parts.append(
            f'''<g fill="none" stroke="{GOLD}" stroke-width="1.35" stroke-linejoin="round">
              <path d="M{x} {y + sy * arm} V{y} H{x + sx * arm}"/>
              <path d="M{x + sx * 8} {y + sy * (arm + 8)} V{y + sy * 8} H{x + sx * (arm + 8)}"/>
              <animate attributeName="stroke-opacity" values="0.55;1;0.55" dur="5s" repeatCount="indefinite"/>
            </g>'''
        )
    return "\n".join(parts)


def build_quote(text: str, script: Font) -> str:
    width, height = 460, 460
    lines = [text]
    size = 34
    for candidate in (36, 32, 28, 24, 20, 17):
        wrapped = wrap(script, text, candidate, 300, tracking=-0.3)
        if len(wrapped) * candidate * 1.15 <= 220:
            lines = wrapped
            size = candidate
            break
    else:
        lines = wrap(script, text, 17, 300, tracking=-0.3)
        size = 17
    block = len(lines) * size * 1.15
    start = height / 2 - block / 2 + size * 0.8
    body = f'''
    {night(width, height)}
    {star_field(width, height, 12, 17)}
    {quote_corners(width, height)}
    {illustration("moon", 188, 24, 84)}
    {constellation(159, 372)}
    {draw_lines(script, lines, width / 2, start, size, CREAM, size * 1.15, "middle", tracking=-0.3)}
    '''
    return document(width, height, "", body, text, "The quote for today.")


def stamp(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:8]


def project_cards(projects: list[dict]) -> str:
    cards = []
    for project in projects:
        alt = " ".join([project["title"], project["description"], project["detail"],
                        ", ".join(project["tags"]), project["action"]])
        cards.append(
            f'<p align="center">\n  <a href="{xml(project["url"])}">'
            f'<img src="assets/profile/cards/{xml(project["id"])}.svg" '
            f'alt="{xml(alt)}" width="100%"></a>\n</p>'
        )
    return "\n".join(cards)


def build_footer() -> str:
    folder = ROOT / "assets/profile"
    activity = inline_svg(folder / "activity.svg", "activity", 0, 0, 620, 560)
    quote = inline_svg(folder / "quote.svg", "quote", 620, 0, 460, 460)
    return document(1080, 560, "", activity + quote, "Activity and daily quote",
                    "Activity on the left and a daily quotation on the right.", fade=False)


def footer_block() -> str:
    version = stamp((ROOT / "assets/profile/profile-footer.svg").read_text(encoding="utf-8"))
    return f'''<p align="center">
<img src="assets/profile/profile-footer.svg?v={version}" alt="Activity and daily quote" width="100%">
</p>'''


def write_readme(profile: dict, projects: list[dict], quote: str, stats: dict) -> None:
    cards = project_cards(projects)
    text = f'''<!--
The pictures are built from the files in content/.

name and the lines under the name: content/profile.json
  name, studies, bio, and reflection appear beside the portrait in profile-header.svg.
account links under the portrait: content/profile.json, the links list
  label is the words beside the icon. url is where a click goes.
  Type the account there. The icon files in assets/profile/icons stay as they are.
  Facebook, GitHub, and LinkedIn are separate pictures, so a click opens url
  instead of opening the picture file.
one project per object, in order: content/projects.json
  image is a PNG or SVG in assets/planets
  imageSide is "left" or "right"
  badge is PERSONAL or TEAM. url and action set the destination and link label.
  description, detail, and tags are the words on the card
stack icons: drop an .svg or .png into assets/stacks, then rebuild.
  name them 01-something.svg, 02-something.svg to set the order
quotes, one per line: content/quotes.txt
  a credit after an em dash is kept in the file and left off the picture
usernames: content/stats.json
  github_username is already set
  leetcode_username and duolingo_username stay empty until you fill them
  with no Duolingo username, the lower number counts up by one each day

Pushing a change in content/ redraws the pictures on GitHub.
The picture address changes with the words, so the page does not keep the old drawing.
-->

{header_block(profile)}

<p align="center">
  <img src="assets/profile/tagline.svg" alt="code that tells a story" width="100%">
</p>

<p align="center">
  <img src="assets/profile/stack-field.svg" alt="stack" width="100%">
</p>

<p align="center">
  <img src="assets/profile/projects-label.svg" alt="projects" width="100%">
</p>

{cards}

{footer_block()}
'''
    save(ROOT / "README.md", text)


def write_preview(profile: dict, projects: list[dict]) -> None:
    cards = project_cards(projects)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Profile preview</title>
  <style>
    body {{ margin: 0; background: #05040a; color: #f6efe4; font-family: Georgia, serif; }}
    main {{ width: min(920px, 100%); margin: 0 auto; padding: 28px 0 80px; }}
    img[width="100%"] {{ display: block; width: 100%; height: auto; }}
    a {{ color: #f7f1e6; text-decoration: none; }}
    main > p:first-child {{ margin-top: 0; }}
  </style>
</head>
<body>
  <main>
    {header_block(profile)}
    <img src="assets/profile/tagline.svg" alt="" width="100%">
    <img src="assets/profile/stack-field.svg" alt="" width="100%">
    <img src="assets/profile/projects-label.svg" alt="" width="100%">
{cards}
    {footer_block()}
  </main>
</body>
</html>
"""
    save(ROOT / "preview.html", html)


def build_all(advance_counter: bool = False) -> None:
    script, serif, italic = load_fonts()
    profile = load_json(ROOT / "content" / "profile.json")
    projects = load_json(ROOT / "content" / "projects.json")
    stats_path = ROOT / "content" / "stats.json"
    stats = load_json(stats_path)
    stats = refresh_stats(stats, advance_counter=advance_counter)
    save(stats_path, json.dumps(stats, indent=2) + "\n")
    save(ROOT / "assets" / "profile" / "star-portrait.svg", build_portrait_panel())
    save(ROOT / "assets" / "profile" / "header-words.svg", build_words_panel(profile, script, italic))
    write_social_icons()
    write_link_labels(profile, serif)
    save(ROOT / "assets/profile/profile-header.svg", build_words_panel(profile, script, italic, combined=True))
    old_header = ROOT / "assets" / "profile" / "header.svg"
    if old_header.exists():
        old_header.unlink()
    save(ROOT / "assets" / "profile" / "tagline.svg", build_tagline(profile, script, italic))
    save(ROOT / "assets" / "profile" / "stack-field.svg", build_stack(script, serif))
    save(ROOT / "assets" / "profile" / "projects-label.svg", build_projects_label(script))
    for project in projects:
        save(ROOT / "assets" / "profile" / "cards" / f"{project['id']}.svg", build_card(project, serif, italic))
    save(ROOT / "assets" / "profile" / "activity.svg", build_activity(stats, script, serif, italic))
    quote = quote_for()
    save(ROOT / "assets" / "profile" / "quote.svg", build_quote(quote, script))
    save(ROOT / "assets/profile/profile-footer.svg", build_footer())
    write_readme(profile, projects, quote, stats)
    write_preview(profile, projects)


def refresh_daily() -> None:
    """Used by the daily workflow. Rewrites the quote and the activity picture only."""
    script, serif, italic = load_fonts()
    stats_path = ROOT / "content" / "stats.json"
    stats = refresh_stats(load_json(stats_path), advance_counter=True)
    save(stats_path, json.dumps(stats, indent=2) + "\n")
    save(ROOT / "assets" / "profile" / "activity.svg", build_activity(stats, script, serif, italic))
    quote = quote_for()
    save(ROOT / "assets" / "profile" / "quote.svg", build_quote(quote, script))
    profile = load_json(ROOT / "content" / "profile.json")
    projects = load_json(ROOT / "content" / "projects.json")
    write_link_labels(profile, serif)
    save(ROOT / "assets/profile/profile-header.svg", build_words_panel(profile, script, italic, combined=True))
    save(ROOT / "assets/profile/profile-footer.svg", build_footer())
    write_readme(profile, projects, quote, stats)
    write_preview(profile, projects)


if __name__ == "__main__":
    build_all(advance_counter=False)

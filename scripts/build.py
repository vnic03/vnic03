#!/usr/bin/env python3
"""Build the profile README and its self-contained Terminal."""

import base64
import json
import tomllib
import math
import mimetypes
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
AVATAR_TYPES = (".gif", ".png", ".jpg", ".jpeg", ".webp")
FRAME = 'x="24" y="84" width="356" height="316"'


def escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

def last_signal(username, now):
    url = f"https://api.github.com/users/{quote(username, safe='')}/events/public?per_page=100"
    try:
        with urlopen(url, timeout=8) as response:
            events = json.load(response)
        if not events:
            return "4H AGO", 12
        seconds = max(0, int((now - timestamp(events[0]["created_at"])).total_seconds()))
    except (OSError, ValueError, IndexError, KeyError, TypeError, AttributeError) as error:
        print(f"GitHub activity unavailable ({error}). Using fallback signal.")
        return "4H AGO", 42

    if seconds < 3600:
        age = f"{seconds // 60}M AGO" if seconds >= 60 else "JUST NOW"
    elif seconds < 86400:
        age = f"{seconds // 3600}H AGO"
    else:
        age = f"{seconds // 86400}D AGO"

    cutoff = 14 * 86400
    activity = 0
    for event in events:
        if (now - timestamp(event["created_at"])).total_seconds() > cutoff:
            break
        if event.get("type") == "PushEvent":
            payload = event.get("payload", {})
            activity += payload.get("size") or len(payload.get("commits", [])) or 1
        else:
            activity += 1

    sync_ratio = min(98, round(12 + 86 * (1 - math.exp(-activity / 15))))
    return age, sync_ratio

def find_avatar(override):
    # Accept a project-relative path or a filename inside assets/.
    candidates = []
    if override:
        candidates.extend([ROOT / override, ASSETS / override])
    candidates.extend(ASSETS / f"avatar{ext}" for ext in AVATAR_TYPES)
    for path in candidates:
        if path.suffix.lower() in AVATAR_TYPES and path.is_file():
            return path
    return None


def camera(profile):
    avatar = find_avatar(profile.get("avatar_file"))
    if avatar is None:
        return f'<rect {FRAME} fill="#111312"/>'

    if avatar.stat().st_size > 2_500_000:
        print(f"Warning: {avatar.name} exceeds 2.5 MB. Base64 adds ~33%, and "
              "GitHub's Camo proxy may fail to render SVGs over ~5 MB.")
    mime = mimetypes.guess_type(avatar.name)[0]
    data = base64.b64encode(avatar.read_bytes()).decode("ascii")
    monochrome = profile.get("monochrome_avatar", False)
    effect = ' style="filter: grayscale(1) contrast(1.06) brightness(.84)"' if monochrome else ""
    image = f"""<image {FRAME} preserveAspectRatio="xMidYMid slice" clip-path="url(#camera)"{effect}
      href="data:{mime};base64,{data}"/>"""
    if not monochrome:
        return image

    # A color blend also tints GIFs in WebKit, where SVG filters can freeze playback.
    return f"""<g style="isolation:isolate">
      <rect {FRAME} fill="#0b0d0c"/>
      {image}
      <rect {FRAME} fill="#96a5a3" style="mix-blend-mode:color"/>
    </g>"""


def waveform(now):
    # Shape three bursts of alternating peaks, varying the trace every six hours.
    period = int(now.timestamp()) // 21600
    points = []
    for i in range(141):
        envelope = max(0, 1 - abs(i - 34) / 18, 1 - abs(i - 72) / 24,
                       .65 - abs(i - 111) / 20)
        noise = (hash((period, i)) % 100) / 100
        peak = (3 + 48 * envelope) * (.15 + .85 * noise)
        points.append(f"{2 * i - 140},{round((-1) ** i * peak)}")
    return " ".join(points)


# Five-bit rows for the fixed title keep its pixels identical on GitHub
# even when the viewer has no terminal fonts installed.
GLYPHS = {
    "P": (30, 17, 17, 30, 16, 16, 16),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "E": (31, 16, 16, 30, 16, 16, 31),
    "S": (15, 16, 16, 14, 1, 1, 30),
    "N": (17, 25, 25, 21, 19, 19, 17),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "D": (30, 17, 17, 17, 17, 17, 30),
    "A": (14, 17, 17, 31, 17, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4),
    "I": (31, 4, 4, 4, 4, 4, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    ".": (0, 0, 0, 0, 0, 6, 6),
}


def bitmap_line(line):
    return "".join(
        f"M{6 * index + col} {row}h1v1h-1z"
        for index, char in enumerate(line)
        for row, bits in enumerate(GLYPHS.get(char, ()))
        for col in range(5) if bits & (16 >> col)
    )


def terminal(profile, now):
    username = profile["username"]
    signal, _ = last_signal(username, now)
    quotes = profile["quotes"]
    message = quotes[now.microsecond % len(quotes)]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="984" height="536"
     viewBox="0 0 984 536" role="img" aria-labelledby="title description">
  <title id="title">{escape(username.upper())} — PRESENT DAY. PRESENT TIME.</title>
  <desc id="description">Last signal {signal}. &gt; {escape(message)}</desc>
  <defs>
    <pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect y="3" width="4" height="1" fill="#000" opacity=".12"/>
    </pattern>
    <clipPath id="camera"><rect {FRAME}/></clipPath>
    <style>
      text {{
        font-family: "IBM Plex Mono", "Terminus", "Lucida Console", "DejaVu Sans Mono", monospace;
        letter-spacing: 1px;
      }}
      .cursor {{ animation: blink 1.1s steps(1, end) infinite; }}
      @keyframes blink {{ 50% {{ opacity: 0; }} }}
      @media (prefers-reduced-motion: reduce) {{ .cursor {{ animation: none; }} }}
    </style>
  </defs>

  <rect width="984" height="536" fill="#0b0d0c"/>
  <g fill="none" stroke="#2a302d" stroke-width="1" shape-rendering="crispEdges">
    <rect x=".5" y=".5" width="983" height="535"/>
    <path d="M1 56.5H983 M1 428.5H983"/>
    <rect x="16.5" y="76.5" width="371" height="331"/>
  </g>

  <g font-size="21" fill="#a3bbb5">
    <text x="20" y="35">{escape(username)}@wired:~</text>
    <text x="964" y="35" text-anchor="end" fill="#94aca7">LAST SIGNAL: <tspan fill="#d4dcd8">{signal}</tspan></text>
  </g>

  {camera(profile)}
  <path transform="translate(420 190) scale(3.45 5)" fill="#d4dcd8" shape-rendering="crispEdges"
        d="{bitmap_line('PRESENT DAY. PRESENT TIME.')}"/>
  <text x="418" y="291" font-size="27" fill="#a3bbb5">&gt; {escape(message)}<tspan dx="4" class="cursor" fill="#d4dcd8">█</tspan></text>

  <g transform="translate(492 482) scale(1.6 .8)">
    <path d="M-295 0H295" stroke="#394844"/>
    <polyline points="{waveform(now)}" stroke="#91aaa6" stroke-width="1.5" stroke-linejoin="bevel" fill="none"/>
  </g>
  <rect width="984" height="536" fill="url(#scanlines)" pointer-events="none"/>
</svg>
"""


def readme(profile):
    links = " · ".join(f"[`{label}`]({url})" for label, url in profile.get("links", {}).items())
    content = "![Terminal](./assets/terminal.svg)"
    if links:
        content += f"\n\n{links}"
    return f'<div align="center">\n\n{content}\n\n</div>\n'


def main():
    profile = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))
    ASSETS.mkdir(exist_ok=True)
    svg = terminal(profile, datetime.now(timezone.utc))
    (ASSETS / "terminal.svg").write_text(svg, encoding="utf-8")
    (ROOT / "README.md").write_text(readme(profile), encoding="utf-8")


if __name__ == "__main__":
    main()

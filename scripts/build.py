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
FRAME = 'x="46" y="46" width="362" height="520"'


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
        return f"""<rect {FRAME} fill="#090f0d"/>
    <rect {FRAME} fill="url(#grid)" opacity=".55"/>
    <g fill="none" stroke="#3b5e4f">
      <path d="M66 288H388 M227 66V250 M227 370V546" stroke-dasharray="2 8"/>
      <path d="M194 269V255H208 M246 255H260V269 M260 307V321H246 M208 321H194V307"/>
      <circle cx="227" cy="288" r="20" stroke-dasharray="1 3"/>
      <path d="M216 288H238 M227 277V299" stroke="#8ce0be"/>
    </g>
    <text x="227" y="350" font-size="12" text-anchor="middle" fill="#86ac9b">[ NO SIGNAL // PLACE assets/avatar.gif OR .png ]</text>"""

    if avatar.stat().st_size > 2_500_000:
        print(f"Warning: {avatar.name} exceeds 2.5 MB. Base64 adds ~33%, and "
              "GitHub's Camo proxy may fail to render SVGs over ~5 MB.")
    mime = mimetypes.guess_type(avatar.name)[0]
    data = base64.b64encode(avatar.read_bytes()).decode("ascii")
    monochrome = profile.get("monochrome_avatar", False)
    effect = ' style="filter: grayscale(1) contrast(1.16)"' if monochrome else ""
    image = f"""<image {FRAME} preserveAspectRatio="xMidYMid slice" clip-path="url(#camera)"{effect}
      href="data:{mime};base64,{data}"/>"""
    if not monochrome:
        return image

    # A color blend also tints GIFs in WebKit, where SVG filters can freeze playback.
    return f"""<g style="isolation:isolate">
      <rect {FRAME} fill="#070a09"/>
      {image}
      <rect {FRAME} fill="#97b1a3" style="mix-blend-mode:color"/>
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


def terminal(profile, now):
    username = profile["username"]
    uptime = (now - timestamp(profile["account_created_at"])).days
    signal, sync_ratio = last_signal(username, now)
    quotes = profile["quotes"]
    message = quotes[now.microsecond % len(quotes)]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="650"
     viewBox="0 0 1200 650" role="img" aria-labelledby="title description">
  <title id="title">Terminal // {escape(username.upper())}</title>
  <desc id="description">Terminal</desc>
  <defs>
    <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M.5 32V.5H32" fill="none" stroke="#121d18"/>
    </pattern>
    <pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse">
      <path d="M0 3.5H4" stroke="#000" opacity=".14"/>
    </pattern>
    <pattern id="scope" width="20" height="20" patternUnits="userSpaceOnUse">
      <path d="M.5 20V.5H20" fill="none" stroke="#182c23"/>
    </pattern>
    <pattern id="stripes" width="7" height="10" patternUnits="userSpaceOnUse" patternTransform="skewX(-25)">
      <rect width="3" height="10" fill="#3b5e4f"/>
    </pattern>
    <clipPath id="camera"><rect {FRAME}/></clipPath>
    <path id="cross" d="M-9 0H9 M0 -9V9" stroke="#8ce0be" stroke-width="1.5"/>
    <style>
      text {{ font-family: "Liberation Mono", "DejaVu Sans Mono", Consolas, monospace; }}
      .glow {{ text-shadow: 0 0 9px #8ce0be44; }}
      .cursor {{ animation: blink 1.1s steps(1, end) infinite; text-shadow: 0 0 8px #8ce0be; }}
      @keyframes blink {{ 50% {{ opacity: 0; }} }}
      @media (prefers-reduced-motion: reduce) {{ .cursor {{ animation: none; }} }}
    </style>
  </defs>

  <rect width="1200" height="650" fill="#070a09"/>
  <rect width="1200" height="650" fill="url(#grid)"/>

  <!-- Camera -->
  <g>
    <rect x="32" y="32" width="390" height="586" fill="#0b1310" stroke="#3b5e4f"/>
    {camera(profile)}
    <rect {FRAME} fill="none" stroke="#3b5e4f"/>
    <use href="#cross" x="46" y="46"/><use href="#cross" x="408" y="46"/>
    <use href="#cross" x="46" y="566"/><use href="#cross" x="408" y="566"/>
    <g fill="#9bbdad" font-size="14">
      <text x="48" y="598">X: 104 // Y: 308</text>
      <text x="406" y="598" text-anchor="end">WIRED_CAMERA_NODE_03</text>
    </g>
  </g>

  <!-- Console -->
  <g fill="#d8f3e8">
    <g stroke="#3b5e4f">
      <rect x="446" y="32" width="722" height="350" fill="#080e0b"/>
      <rect x="446" y="32" width="722" height="58" fill="#102119"/>
    </g>
    <path d="M471 70L479 52 M479 70L487 52 M487 70L495 52" stroke="#8ce0be" stroke-width="4"/>
    <text x="510" y="67" font-size="16">SECTION_09 // TERMINAL</text>
    <circle cx="1020" cy="61" r="4" fill="#8ce0be"/>
    <text x="1144" y="67" text-anchor="end" font-size="16" fill="#8ce0be">SYS: ONLINE</text>

    <text class="glow" x="478" y="169" font-size="40" font-weight="bold" letter-spacing="1">PRESENT DAY. PRESENT TIME.</text>
    <path d="M478 195H1136" stroke="#253d32" stroke-dasharray="4 5"/>
    <g font-size="23">
      <text x="478" y="239"><tspan fill="#8ce0be">USER:</tspan> {escape(username.upper())}</text>
      <text x="478" y="280"><tspan fill="#8ce0be">LAST SIGNAL:</tspan> {signal}</text>
    </g>
    <text class="glow" x="478" y="346" font-size="25" fill="#8ce0be">&gt; {escape(message)} <tspan class="cursor">█</tspan></text>
  </g>

  <!-- System telemetry -->
  <g stroke="#3b5e4f" fill="#0a120f">
    <rect x="446" y="402" width="393" height="138"/>
    <rect x="857" y="402" width="311" height="138"/>
  </g>
  <g font-size="20" fill="#8ce0be">
    <text x="470" y="442">[ WIRED STATUS: <tspan fill="#d8f3e8">{escape(profile["status"])}</tspan> ]</text>
    <text x="470" y="478">[ SYS UPTIME: <tspan fill="#d8f3e8">{uptime} DAYS</tspan> ]</text>
    <text x="470" y="514">[ SYNC RATIO: <tspan fill="d8f3e8">{sync_ratio}%</tspan> ]</text>
  </g>
  <g transform="translate(1012 471)">
    <rect x="-144" y="-58" width="288" height="116" fill="url(#scope)"/>
    <path d="M-144 0H144 M0 -58V58" stroke="#3b5e4f" stroke-dasharray="3 3"/>
    <polyline points="{waveform(now)}" stroke="#8ce0be" stroke-width="1.6" stroke-linejoin="round" fill="none"/>
  </g>

  <!-- Bus -->
  <rect x="446" y="560" width="722" height="58" fill="#0b1310" stroke="#3b5e4f"/>
  <g fill="#8ce0be" font-size="17" letter-spacing="1">
    <text x="470" y="595">[ WIRED ]</text>
    <text x="614" y="595">[ GHOST ]</text>
    <text x="758" y="595">[ SHELL ]</text>
  </g>
  <rect x="980" y="582" width="164" height="14" fill="url(#stripes)"/>
  <rect width="1200" height="650" fill="url(#scanlines)" pointer-events="none"/>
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

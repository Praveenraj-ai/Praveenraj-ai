"""Build public-only SVG telemetry from the official GitHub REST API."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
import json
import os
from pathlib import Path
import urllib.request

USERNAME = "Praveenraj-ai"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
ROOT = "https://api.github.com"
COLORS = ["#241934", "#54318b", "#8551ce", "#ac76fa", "#e0b9ff"]


def get(path):
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "system-monarch-public-profile"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(ROOT + path, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def pages(path, max_pages=100):
    results = []
    for page in range(1, max_pages + 1):
        chunk = get(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        if not isinstance(chunk, list):
            raise ValueError("Unexpected API response")
        results.extend(chunk)
        if len(chunk) < 100:
            return results
    if max_pages == 3:
        return results  # Events endpoint is capped.
    raise ValueError("Repository pagination cap reached; no partial stats published")


def public_metrics(user, repos):
    if user.get("login", "").casefold() != USERNAME.casefold():
        raise ValueError("Unexpected GitHub account")
    owned = [r for r in repos if r.get("private") is False
             and r.get("owner", {}).get("login", "").casefold() == USERNAME.casefold()]
    unique = {r["id"]: r for r in owned}
    return len(unique), sum(r["stargazers_count"] for r in unique.values()), user["followers"]


def event_counts(events, now):
    # Last 28 calendar dates including today (UTC); today is partial.
    days = [(now.date() - timedelta(days=27-i)) for i in range(28)]
    seen, counts = set(), Counter()
    for event in events:
        if event.get("public") is not True or not event.get("id") or event["id"] in seen:
            continue
        seen.add(event["id"])
        day = datetime.fromisoformat(event["created_at"].replace("Z", "+00:00")).date()
        if day in days:
            counts[day] += 1
    return days, [counts[d] for d in days]


def svg_start(height, title):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" role="img" aria-label="{escape(title, quote=True)}">
  <rect x="1" y="1" width="958" height="{height-2}" rx="16" fill="#100b20" stroke="#7954bc" stroke-width="2"/>
  <path d="M26 20h62m-62 0v16 M934 20h-62m62 0v16" stroke="#bd8aff" stroke-width="2" fill="none"/>
  <g font-family="system-ui, Arial, sans-serif">'''


def txt(x, y, value, size=18, fill="#eae2ff", weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>'


def finish(parts):
    return "\n".join(parts + ["</g></svg>"]) + "\n"


def stats_svg(metrics=None, stamp=None):
    p = [svg_start(194, "Public GitHub statistics"),
         txt(32, 44, "PUBLIC SYSTEM TELEMETRY", 21, "#c99bff", 700)]
    for x, label, value in zip((32, 345, 658),
                              ("Public repositories", "Stars on owned repos", "Followers"),
                              metrics if metrics is not None else ("—", "—", "—")):
        p += [f'<rect x="{x}" y="61" width="270" height="84" rx="10" fill="#1b1231" stroke="#433063"/>',
              txt(x+16, 86, label, 15, "#b6a6d3"),
              txt(x+16, 128, f"{value:,}" if isinstance(value, int) else value, 36, "#f0dcff", 700)]
    p.append(txt(32, 174, "Updated " + stamp + " · GitHub REST API · public only" if stamp else
                 "Pending first successful refresh · no metrics available yet", 15, "#bcacd8"))
    return finish(p)


def activity_svg(days=None, counts=None, stamp=None, capped=False):
    p = [svg_start(236, "Recent public GitHub events"),
         txt(32, 44, "RECENT PUBLIC ACTIVITY", 21, "#c99bff", 700)]
    if counts is None:
        p += [txt(32, 105, "Awaiting first successful public API refresh", 24, "#eae2ff", 600),
              txt(32, 140, "No event counts have been invented.", 17, "#bcacd8")]
    else:
        p += [txt(928, 44, f"{sum(counts):,} returned events", 20, "#e9d9ff", 600, "end")]
        high = max(1, max(counts))
        for i, (day, count) in enumerate(zip(days, counts)):
            x = 32 + 32*i
            h = max(3, round(76*count/high))
            color = COLORS[0] if not count else COLORS[min(4, 1+int(3*count/high))]
            p.append(f'<rect x="{x}" y="{139-h}" width="24" height="{h}" rx="3" fill="{color}"><title>{day}: {count} public events returned</title></rect>')
        p += [f'<path d="M32 143H920" stroke="#62517e" stroke-width="1"/>',
              txt(32, 166, days[0].strftime("%d %b"), 15, "#bcacd8"),
              txt(920, 166, days[-1].strftime("%d %b") + " (UTC; partial)", 15, "#bcacd8", anchor="end"),
              txt(32, 192, "Returned events only · not contributions · cap/latency may omit events"
                  if capped else "Returned events only · not contributions · subject to API latency/caps", 15, "#bcacd8")]
    p.append(txt(32, 219, "Updated " + stamp if stamp else "Refresh: daily after setup", 15, "#bcacd8"))
    return finish(p)


def main():
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y-%m-%d %H:%M UTC")
    user = get(f"/users/{USERNAME}")
    repos = pages(f"/users/{USERNAME}/repos?type=owner")
    events = pages(f"/users/{USERNAME}/events/public", max_pages=3)
    metrics = public_metrics(user, repos)
    days, counts = event_counts(events, now)
    # Render both before touching disk; errors leave previous snapshot intact.
    stats = stats_svg(metrics, stamp)
    activity = activity_svg(days, counts, stamp, capped=len(events) >= 300)
    ASSETS.mkdir(exist_ok=True)
    for name, content in (("public-stats.svg", stats), ("public-activity.svg", activity)):
        target = ASSETS / name
        temp = target.with_suffix(".tmp")
        temp.write_text(content, encoding="utf-8")
        temp.replace(target)
    print("Refreshed public-only telemetry successfully.")


if __name__ == "__main__":
    main()

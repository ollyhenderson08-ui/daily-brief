#!/usr/bin/env python3
"""Build feed.xml (Apple Podcasts RSS) from the MP3s in SITE/episodes, pruning old ones.

Usage: make_feed.py SITE_DIR BASE_URL [KEEP_DAYS]
Each episode is SITE/episodes/the-daily-brief-YYYY-MM-DD.mp3, with an optional
matching .txt holding a one-paragraph description.
"""
import subprocess, sys
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

site, base = Path(sys.argv[1]), sys.argv[2].rstrip("/")
keep = int(sys.argv[3]) if len(sys.argv) > 3 else 14
eps = sorted((site / "episodes").glob("the-daily-brief-*.mp3"), reverse=True)
for old in eps[keep:]:
    old.unlink(); old.with_suffix(".txt").unlink(missing_ok=True)
eps = eps[:keep]

def duration(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout
    s = int(float(out.strip() or 0)); return f"{s//3600:02d}:{s%3600//60:02d}:{s%60:02d}"

items = []
for p in eps:
    date = p.stem.removeprefix("the-daily-brief-")
    d = datetime.strptime(date, "%Y-%m-%d").replace(hour=10, tzinfo=timezone.utc)
    desc_file = p.with_suffix(".txt")
    desc = desc_file.read_text().strip() if desc_file.exists() else "Today's AI, tech and cyber security briefing."
    title = f"The Daily Brief – {d.strftime('%A %-d %B %Y')}"
    url = f"{base}/episodes/{p.name}"
    items.append(f"""    <item>
      <title>{escape(title)}</title>
      <description>{escape(desc)}</description>
      <enclosure url="{url}" length="{p.stat().st_size}" type="audio/mpeg"/>
      <guid isPermaLink="false">daily-brief-{date}</guid>
      <pubDate>{format_datetime(d)}</pubDate>
      <itunes:duration>{duration(p)}</itunes:duration>
      <itunes:explicit>false</itunes:explicit>
    </item>""")

feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>The Daily Brief: AI, Tech &amp; Cyber Security</title>
    <link>{base}/</link>
    <language>en</language>
    <description>A private 20-minute daily briefing on AI, technology and cyber security, for tech product managers working with engineering in financial services. Researched and produced with Anthropic's Claude.</description>
    <itunes:author>The Daily Brief</itunes:author>
    <itunes:image href="{base}/cover.png"/>
    <itunes:category text="Technology"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:block>Yes</itunes:block>
{chr(10).join(items)}
  </channel>
</rss>
"""
(site / "feed.xml").write_text(feed)
print(f"feed.xml: {len(items)} episodes")

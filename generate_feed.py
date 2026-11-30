import json, os, re, html
from datetime import datetime, timezone
from email.utils import format_datetime
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from xml.sax.saxutils import escape

KEY = os.environ["YOUVERSION_API_KEY"]
BASE = "https://api.youversion.com"
# основной перевод первым, дальше запасные
BIBLES = [(143, "NRT"), (840, "CARS-A"), (385, "CARS")]
KEEP = 30  # сколько последних стихов хранить в ленте


def get(path):
    req = Request(BASE + path, headers={"X-YVP-App-Key": KEY})
    with urlopen(req, timeout=30) as r:
        return json.load(r)


now = datetime.now(timezone.utc)
day = min(now.timetuple().tm_yday, 365)

votd = get(f"/v1/verse_of_the_days/{day}")
passage_id = votd["passage_id"]

passage, used_id, used_abbr = None, BIBLES[0][0], BIBLES[0][1]
for bid, abbr in BIBLES:
    try:
        passage = get(f"/v1/bibles/{bid}/passages/{passage_id}")
        used_id, used_abbr = bid, abbr
        break
    except HTTPError as e:
        print(f"{abbr}: {passage_id} -> {e.code}")

if passage:
    text = re.sub(r"<[^>]+>", " ", passage["content"])
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    reference = passage.get("reference") or passage_id
    if used_abbr != BIBLES[0][1]:
        text += f" ({used_abbr})"
    # стих в заголовке, потому что Smart Launcher показывает в карточке только заголовок
    title = f"{text} — {reference}"
else:
    text = "Текст этого стиха не удалось получить. Откройте стих по ссылке."
    reference = passage_id
    title = f"Стих дня: {reference}"

link = f"https://www.bible.com/bible/{used_id}/{passage_id.split('-')[0]}.{used_abbr}"

item = {
    "guid": now.strftime("%Y-%m-%d"),
    "title": title,
    "text": text,
    "link": link,
    "date": format_datetime(now),
}

items = []
if os.path.exists("items.json"):
    with open("items.json", encoding="utf-8") as f:
        items = json.load(f)
items = [i for i in items if i["guid"] != item["guid"]]
items.insert(0, item)
items = items[:KEEP]

with open("items.json", "w", encoding="utf-8") as f:
    json.dump(items, f, ensure_ascii=False, indent=1)

entries = "".join(
    f"""
  <item>
   <title>{escape(i['title'])}</title>
   <link>{escape(i['link'])}</link>
   <guid isPermaLink="false">{escape(i['guid'])}</guid>
   <pubDate>{i['date']}</pubDate>
   <description>{escape(i['text'])}</description>
  </item>"""
    for i in items
)

feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
 <channel>
  <title>Стих дня</title>
  <link>https://www.bible.com/verse-of-the-day</link>
  <description>Стих дня, Новый русский перевод (YouVersion)</description>
  <language>ru</language>{entries}
 </channel>
</rss>
"""

with open("feed.xml", "w", encoding="utf-8") as f:
    f.write(feed)
print("OK:", item["title"])

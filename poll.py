import hashlib
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
import requests

CF_ACCOUNT_ID = os.environ["CF_ACCOUNT_ID"]
CF_D1_DATABASE_ID = os.environ["CF_D1_DATABASE_ID"]
CF_API_TOKEN = os.environ["CF_API_TOKEN"]
DISCORD_BOT_TOKEN = os.environ["DISCORD_BOT_TOKEN"]
DISCORD_CHANNEL_ID = os.environ["DISCORD_CHANNEL_ID"]

D1_URL = (
    f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}"
    f"/d1/database/{CF_D1_DATABASE_ID}/query"
)

CATEGORIES = {
    "synthesizers": [
        "synthesizer", "synth", "roland", "korg", "moog", "prophet",
        "ensoniq", "eurorack", "drum machine", "yamaha dx", "old keyboard", "microkorg",
    ],
    "gaming": [
        "gamecube", "n64", "snes", "ps2", "game boy", "crt tv",
        "old nintendo", "lot of games",
    ],
    "audio": [
        "marantz", "sansui", "pioneer", "kenwood", "technics", "turntable",
        "receiver", "tube amp", "studio monitor",
    ],
    "computers": [
        "thinkpad", "optiplex", "rtx", "gpu", "macbook",
        "mechanical keyboard", "gaming computer", "pc setup",
    ],
    "cameras": [
        "canon", "nikon", "pentax", "olympus", "minolta",
        "35mm", "film camera", "camcorder",
    ],
    "antiques_tools": [
        "stanley", "starrett", "snap-on", "machinist", "griswold",
        "wagner", "pyrex", "mid-century", "mcm",
    ],
    "historical": [
        "military", "wwii", "vintage map", "vintage lures",
        "tackle box", "advertising sign", "postcards",
    ],
}

URGENCY_WORDS = [
    "moving", "must go", "today only", "estate", "grandpa", "college",
    "storage cleanout", "downsizing", "obo", "make offer", "untested", "bundle", "lot",
]


def d1_query(sql, params=None):
    headers = {
        "Authorization": f"Bearer {CF_API_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {"sql": sql, "params": params or []}
    r = requests.post(D1_URL, headers=headers, json=payload, timeout=15)
    r.raise_for_status()
    return r.json()["result"][0]["results"]


def parse_price(text):
    m = re.search(r"\$([0-9,]+)", text)
    return float(m.group(1).replace(",", "")) if m else None


def classify_and_score(title, desc):
    blob = f"{title} {desc}".lower()
    matched_cat = None
    for cat, words in CATEGORIES.items():
        if any(w in blob for w in words):
            matched_cat = cat
            break
    urgency = sum(1 for w in URGENCY_WORDS if w in blob)
    return matched_cat, urgency


def send_discord_alert(listing):
    url = f"https://discord.com/api/v10/channels/{DISCORD_CHANNEL_ID}/messages"
    headers = {
        "Authorization": f"Bot {DISCORD_BOT_TOKEN}",
        "Content-Type": "application/json",
    }

    price_str = (
        f"${listing['asking_price']:.0f}"
        if listing["asking_price"] is not None
        else "Unlisted"
    )
    w1_str = (
        f"${listing['wave1_offer']:.0f}"
        if listing["wave1_offer"] is not None
        else "TBD"
    )
    w2_str = (
        f"${listing['wave2_offer']:.0f}"
        if listing["wave2_offer"] is not None
        else "TBD"
    )

    payload = {
        "embeds": [
            {
                "title": listing["title"][:240],
                "url": listing["url"],
                "color": 0x00B894,
                "fields": [
                    {"name": "Asking", "value": price_str, "inline": True},
                    {"name": "Category", "value": listing["category"], "inline": True},
                    {
                        "name": "Urgency Hits",
                        "value": str(listing["urgency_score"]),
                        "inline": True,
                    },
                    {"name": "Wave 1 (Anchor)", "value": w1_str, "inline": True},
                    {"name": "Wave 2 (Closer)", "value": w2_str, "inline": True},
                ],
            }
        ],
        "components": [
            {
                "type": 1,
                "components": [
                    {
                        "type": 2,
                        "style": 1,
                        "label": "Claim Wave 1",
                        "custom_id": f"claim_w1:w1:{listing['id']}",
                    },
                    {
                        "type": 2,
                        "style": 3,
                        "label": "Claim Wave 2",
                        "custom_id": f"claim_w2:w2:{listing['id']}",
                    },
                ],
            }
        ],
    }
    r = requests.post(url, headers=headers, json=payload, timeout=15)
    print(f"  -> Discord POST status={r.status_code} for {listing['id']}")
    r.raise_for_status()


def main():
    configs = {row["scope"]: row for row in d1_query("SELECT * FROM roi_config")}
    print(f"Loaded {len(configs)} roi_config rows from D1")

    search_terms = [
        "synthesizer", "roland", "korg", "gamecube", "n64",
        "turntable", "marantz", "estate", "moving lot",
    ]
    total_new = 0

    for term in search_terms:
        q = urllib.parse.quote(term)
        rss_url = (
            f"https://austin.craigslist.org/search/sss"
            f"?query={q}&postal=78641&search_distance=25&format=rss"
        )
        resp = requests.get(
            rss_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36"
                )
            },
            timeout=15,
        )
        print(f"[{term}] HTTP {resp.status_code} | bytes={len(resp.text)}")
        if resp.status_code != 200:
            continue

        try:
            root = ET.fromstring(resp.text)
        except ET.ParseError as e:
            print(f"[{term}] XML parse error: {e} | snippet={resp.text[:150]!r}")
            continue

        ns = {"rss": "http://purl.org/rss/1.0/"}
        items = root.findall("rss:item", ns)
        print(f"[{term}] rss:item count={len(items)} | root_tag={root.tag}")

        for item in items[:10]:
            title = item.findtext("rss:title", "", ns)
            link = item.findtext("rss:link", "", ns)
            desc = item.findtext("rss:description", "", ns)
            if not link:
                continue

            lid = hashlib.sha1(link.encode()).hexdigest()[:12]
            if d1_query("SELECT id FROM listings WHERE id = ?", [lid]):
                continue

            cat, urgency = classify_and_score(title, desc)
            cat = cat or "general"
            asking = parse_price(title)
            cfg = configs.get(cat, configs.get("default", {"min_ask_ratio": 0.40}))

            wave1 = (
                round(asking * max(cfg.get("min_ask_ratio", 0.40), 0.45))
                if asking is not None
                else None
            )
            wave2 = round(asking * 0.65) if asking is not None else None

            d1_query(
                (
                    "INSERT INTO listings "
                    "(id, source, title, url, asking_price, category, "
                    "urgency_score, wave1_offer, wave2_offer) "
                    "VALUES (?, 'craigslist', ?, ?, ?, ?, ?, ?, ?)"
                ),
                [lid, title, link, asking, cat, urgency, wave1, wave2],
            )
            send_discord_alert(
                {
                    "id": lid,
                    "title": title,
                    "url": link,
                    "asking_price": asking,
                    "category": cat,
                    "urgency_score": urgency,
                    "wave1_offer": wave1,
                    "wave2_offer": wave2,
                }
            )
            total_new += 1

    print(f"Done. Total new alerts sent: {total_new}")


if __name__ == "__main__":
    main()

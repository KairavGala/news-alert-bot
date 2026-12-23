import os, json, feedparser, requests
from openai import OpenAI

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
MODEL_ID = os.environ.get("MODEL_ID", "deepseek-chat")
client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)

RSS_FEEDS = [
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://www.moneycontrol.com/rss/buzzingstocks.xml",
    "https://www.livemint.com/rss/markets",
    "https://www.business-standard.com/rss/markets-106.rss",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258",
    "https://feeds.finance.yahoo.com/rss/2.0/headline?s=NVDA,MU,AAPL,MSFT,TSLA&region=US&lang=en-US",
    "https://feeds.marketwatch.com/marketwatch/topstories/",
]

STATE_FILE = "seen.json"
seen = set(json.load(open(STATE_FILE))) if os.path.exists(STATE_FILE) else set()

def send_telegram(msg: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "Markdown"}, timeout=15)

def evaluate_headline(title: str, summary: str) -> str | None:
    prompt = f"""You are a breaking-news trading analyst.
Headline: {title}
Summary: {summary}

If this is a high-impact catalyst (earnings surprise, index inclusion, major contract, guidance change, RBI/Fed move, regulatory ruling) worth manually reviewing for a trade right now, reply with:
SIGNAL: [BUY/SELL/WATCH] | [TICKER] | [1-sentence reason]

Otherwise reply with exactly: NONE"""
    res = client.chat.completions.create(
        model=MODEL_ID,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=80,
        timeout=20,
    )
    out = res.choices[0].message.content.strip()
    return None if out == "NONE" else out

new_seen = list(seen)
for feed_url in RSS_FEEDS:
    try:
        feed = feedparser.parse(feed_url)
        for entry in feed.entries[:8]:
            uid = entry.get("id", entry.link)
            if uid in seen:
                continue
            seen.add(uid)
            new_seen.append(uid)
            signal = evaluate_headline(entry.title, entry.get("summary", ""))
            if signal:
                send_telegram(f"🚨 *Trade Alert*\n{signal}\n\n_{entry.title}_\n{entry.link}")
    except Exception as e:
        print(f"Feed error ({feed_url}): {e}")

with open(STATE_FILE, "w") as f:
    json.dump(new_seen[-500:], f)

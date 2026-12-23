import os, json, feedparser, requests
from datetime import datetime, timezone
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
LOG_FILE = "alerts_log.json"

seen = set(json.load(open(STATE_FILE))) if os.path.exists(STATE_FILE) else set()
alerts_log = json.load(open(LOG_FILE)) if os.path.exists(LOG_FILE) else []

def send_telegram(msg: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(
        url,
        json={"chat_id": TELEGRAM_CHAT_ID, "text": msg, "disable_web_page_preview": False},
        timeout=15,
    )

def analyze_headline(title: str, summary: str) -> str | None:
    prompt = f"""You are a sharp, decisive trading research assistant helping a retail trader in India (NSE/BSE + US stocks).
Analyze this news:
Headline: {title}
Summary: {summary}

If this is NOT a genuinely market-moving catalyst (earnings surprise, guidance shift, major contract/order, index change, RBI/Fed/inflation surprise, regulatory ruling, M&A), reply with EXACTLY: NONE

Otherwise, do NOT default to vague "WATCH" calls. Pick the single most sensible directional action based on risk-reward and write a punchy review in this exact format:
CALL: [BUY IDEA / BUY THE DIP / MOMENTUM BREAKOUT / SELL / SHORT IDEA / TAKE PROFIT / HEDGE / SKIP] | [TICKER or INDEX] (Conviction: High/Med)
WHY IT COULD PROFIT: (1-2 sentences on the specific catalyst and why upside/downside favors making a move here)
PLAN: (Entry/trigger zone | Target zone | Stop/Invalidation level)
CHECK: (1 quick thing to confirm before entering — e.g., volume, opening range, bond yields, or Nifty/US futures)"""

    res = client.chat.completions.create(
        model=MODEL_ID,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=220,
        timeout=25,
    )
    out = res.choices[0].message.content.strip()
    return None if out.upper() == "NONE" else out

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
            review = analyze_headline(entry.title, entry.get("summary", ""))
            if review:
                msg = f"📊 Trade Setup\n\n{review}\n\n📰 {entry.title}\n{entry.link}"
                send_telegram(msg)
                alerts_log.append({
                    "time": datetime.now(timezone.utc).isoformat(),
                    "title": entry.title,
                    "link": entry.link,
                    "review": review,
                })
    except Exception as e:
        print(f"Feed error ({feed_url}): {e}")

with open(STATE_FILE, "w") as f:
    json.dump(new_seen[-500:], f)
with open(LOG_FILE, "w") as f:
    json.dump(alerts_log[-100:], f, indent=2)

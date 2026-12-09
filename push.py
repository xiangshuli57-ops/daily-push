import os, re, json, feedparser, requests
from datetime import datetime, timezone, timedelta

FEEDS = {
    "财联社电报": {
        "url": "https://rss.injahow.cn/cls/telegraph",
        "max_hours": 24,
    },
    "国务院政策": {
        "url": "https://rss.injahow.cn/gov/zhengce/zuixin",
        "max_hours": 24,
    },
    "OpenAI": {
        "url": "https://openai.com/news/rss.xml",
        "max_hours": 48,
    },
    "Google DeepMind": {
        "url": "https://deepmind.google/blog/rss.xml",
        "max_hours": 48,
    },
    "Hugging Face": {
        "url": "https://huggingface.co/blog/feed.xml",
        "max_hours": 48,
    },
    "BBC Learning English": {
        "url": "https://plink.anyfeeder.com/bbc/learningenglish",
        "max_hours": 48,
    },
    "Kitco金价新闻": {
        "url": "https://feeds.kitco.com/MarketNuggets",
        "max_hours": 48,
    },
    "Two Minute Papers": {
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCghJTNTO9kcDeUFXMuSDGLQ",
        "max_hours": 48,
    },
    "Yannic Kilcher": {
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCZHmQk67mSJgfCCTn7xBfew",
        "max_hours": 48,
    },
}

MAX_ITEMS = 5
TOKEN = os.environ["PUSHPLUS_TOKEN"]
PUSHED_FILE = "pushed_guids.json"

def load_pushed():
    if os.path.exists(PUSHED_FILE):
        with open(PUSHED_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()

def save_pushed(guids):
    with open(PUSHED_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(guids)[-500:], f, ensure_ascii=False)

def get_image(e):
    for key in ("media_content", "media_thumbnail"):
        for m in e.get(key, []):
            if m.get("url"):
                return m["url"]
    html = e.content[0].get("value", "") if e.get("content") else e.get("summary", "")
    imgs = re.findall(r'<img[^>]+src=["\']([^"\']+)', html)
    if imgs:
        return imgs[0]
    m = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", e.get("link", ""))
    if m:
        return f"https://i.ytimg.com/vi/{m.group(1)}/hqdefault.jpg"
    return None

def fetch():
    now = datetime.now(timezone.utc)
    seen = load_pushed()
    items = []

    for name, cfg in FEEDS.items():
        cutoff = now - timedelta(hours=cfg["max_hours"])
        try:
            feed = feedparser.parse(cfg["url"])
        except Exception as e:
            print(f"[跳过] {name}: {e}")
            continue

        for e in feed.entries[:MAX_ITEMS]:
            gid = e.get("id") or e.get("link")
            if not gid or gid in seen:
                continue
            seen.add(gid)

            p = e.get("published_parsed") or e.get("updated_parsed")
            if p:
                pub_dt = datetime(*p[:6], tzinfo=timezone.utc)
                if pub_dt < cutoff:
                    continue

            items.append({
                "src": name,
                "title": e.get("title", "(无标题)").strip(),
                "link": e.get("link", ""),
                "img": get_image(e),
                "guid": gid,
            })

    return items, seen

def send(items):
    blocks = []
    for it in items:
        img = ""
        if it["img"]:
            img = '< img src="' + it["img"] + '" style="max-width:100%;border-radius:8px;margin:6px 0;">'
        
        block = '<div style="margin-bottom:20px;border-bottom:1px solid #eee;padding-bottom:12px;">'
        block = block + '<p style="font-size:12px;color:#888;margin:0;">' + it["src"] + '</p >'
        block = block + img
        block = block + '<p style="font-size:16px;font-weight:bold;margin:6px 0;">'
        block = block + '<a href="' + it["link"] + '" style="color:#1a73e8;text-decoration:none;">' + it["title"] + '</a >'
        block = block + '</p ></div>'
        blocks.append(block)

    content = "".join(blocks)
    if len(content) > 18000:
        content = content[:18000] + "<p>（内容过长，已截断）</p >"

    r = requests.post(
        "https://www.pushplus.plus/send",
        json={
            "token": TOKEN,
            "title": "今日简报",
            "content": content,
            "template": "html",
        },
        timeout=30,
    )
    print(r.status_code, r.text)

if __name__ == "__main__":
    items, seen = fetch()
    print(f"共收集 {len(items)} 条")
    if items:
        send(items)
        save_pushed(seen)
    else:
        print("没有新内容，不推送。")

"""อัปเดต data.json: เกมขายดีบน Steam ไทย + เกมใน games.json"""
import json, os, re, sys, time, urllib.request
from datetime import datetime, timezone

API = "https://store.steampowered.com/api/appdetails?cc=th&l=english&appids="
SEARCH = ("https://store.steampowered.com/search/results/?filter=topsellers"
          "&category1=998&cc=th&l=english&infinite=1&count=50&start=")
MAX_GAMES = 500

def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        data = json.load(r)
    time.sleep(1.5)  # กันโดนจำกัดคำขอ
    return data

def set_price(g, p):
    if p.get("currency") != "THB":
        return
    g["price"] = p["final"] / 100
    g["full"] = p["initial"] / 100
    g["discount"] = p["discount_percent"]
    g["low"] = g["price"] if g.get("low") is None else min(g["low"], g["price"])

def popular():
    ids = []
    for start in (0, 50, 100):
        try:
            html = get(SEARCH + str(start))["results_html"]
            ids += [int(i) for i in re.findall(r'data-ds-appid="(\d+)"', html)]
        except Exception as e:
            print(f"ข้ามรายการขายดี: {e}", file=sys.stderr)
    return ids

def main():
    old = {}
    if os.path.exists("data.json"):
        with open("data.json", encoding="utf-8") as f:
            old = {g["id"]: g for g in json.load(f)["games"]}
    with open("games.json") as f:
        mine = json.load(f)
    ids = list(dict.fromkeys(mine + popular() + list(old)))[:MAX_GAMES]
    games = {i: old.get(i, {"id": i, "name": "", "img": "", "price": None,
                            "full": None, "discount": 0, "low": None}) for i in ids}
    ok = 0

    for n in range(0, len(ids), 50):  # ราคา ขอทีละ 50 เกม
        part = ids[n:n + 50]
        try:
            res = get(API + ",".join(map(str, part)) + "&filters=price_overview")
            for i in part:
                e = res.get(str(i)) or {}
                data = e.get("data")
                if e.get("success") and isinstance(data, dict) and data.get("price_overview"):
                    set_price(games[i], data["price_overview"])
                    ok += 1
        except Exception as e:
            print(f"ข้ามราคาชุดหนึ่ง: {e}", file=sys.stderr)

    fails = 0
    for g in games.values():  # ชื่อและรูป เฉพาะเกมใหม่
        if g["name"]:
            continue
        if fails >= 5:
            break
        try:
            e = get(API + f"{g['id']}&filters=basic,price_overview")[str(g["id"])]
            if e["success"]:
                d = e["data"]
                g["name"], g["img"] = d["name"], d.get("header_image", "")
                if d.get("price_overview"):
                    set_price(g, d["price_overview"])
                elif d.get("is_free"):
                    g["price"] = 0
                ok += 1
            fails = 0
        except Exception as e:
            fails += 1
            print(f"ข้าม {g['id']}: {e}", file=sys.stderr)

    if not ok:
        sys.exit("ดึงข้อมูลไม่ได้เลย จึงไม่เขียนทับของเดิม")
    out = {"updated": datetime.now(timezone.utc).isoformat(), "games": list(games.values())}
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
    print(f"บันทึก {len(games)} เกม")

if __name__ == "__main__":
    main()

"""Check URBAN PARADISE (Hsinchu Big City) lunch availability and push to ntfy."""
import datetime
import json
import os
import sys
import urllib.request

STORE_ID = os.environ.get("STORE_ID", "S2607230001")  # 新竹巨城店
DATES = os.environ.get("DATES", "2026-12-11,2026-12-14").split(",")
PEOPLE = int(os.environ.get("PEOPLE", "1"))
MEAL_PERIOD = os.environ.get("MEAL_PERIOD", "lunch")
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
FORCE_TEST = os.environ.get("FORCE_TEST", "false") == "true"

BOOKING_URL = "https://www.feastogether.com.tw/booking/URBANPARADISE"
API = "https://www.feastogether.com.tw/api/booking/searchBookingAble"
TW = datetime.timezone(datetime.timedelta(hours=8))


def get_open_times(date):
    body = json.dumps({"storeId": STORE_ID, "adult": PEOPLE, "child": 0,
                       "mealPeriod": MEAL_PERIOD, "mealDate": date}).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Origin": "https://www.feastogether.com.tw",
        "Referer": BOOKING_URL,
        "User-Agent": "Mozilla/5.0",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read()
    try:
        data = json.loads(raw)
    except ValueError:
        import re
        title = re.search(rb"<title>(.*?)</title>", raw, re.S)
        raise RuntimeError(f"non-JSON response (HTTP {r.status}), page title: "
                           f"{title.group(1).decode(errors='replace').strip() if title else raw[:200]!r}") from None
    if data.get("statusCode") != 1000:
        raise RuntimeError(f"API error: {data}")
    return [t["time"] for t in data["result"]["targetTimes"] if t.get("isEnable")]


def notify(title, msg):
    if not NTFY_TOPIC:
        print("NTFY_TOPIC not set; skip push")
        return
    req = urllib.request.Request(f"https://ntfy.sh/{NTFY_TOPIC}", data=msg.encode(), method="POST",
                                 headers={"Title": title, "Priority": "urgent", "Click": BOOKING_URL})
    urllib.request.urlopen(req, timeout=20).read()


def main():
    today = datetime.datetime.now(TW).date().isoformat()
    dates = [d.strip() for d in DATES if d.strip() >= today]
    if not dates and not FORCE_TEST:
        print("All target dates have passed; nothing to check.")
        return 0

    found, errors = [], 0
    for d in dates:
        try:
            times = get_open_times(d)
            print(f"{d}: {'open ' + ', '.join(times) if times else 'full'}")
            found += [f"{d} {t}" for t in times]
        except Exception as e:  # noqa: BLE001
            errors += 1
            print(f"{d}: check failed: {e}")

    if found:
        notify("[Cloud] Urban Paradise slot open",
               f"☁️ 雲端偵測：午餐 {PEOPLE} 位空出 {'; '.join(found)}，請立即訂位！")
    elif FORCE_TEST:
        notify("[Cloud] Urban Paradise monitor test", "☁️ 雲端監控測試推播：收到代表雲端設定成功")
    return 1 if errors == len(dates) and dates else 0


if __name__ == "__main__":
    sys.exit(main())

"""data.json → bali.ics (구독용 캘린더). build.py가 함께 부른다.
공개 파일이라 예약번호·실명·여권 정보는 넣지 않는다(일정·장소·이동 메모만)."""
import json, hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).parent
WITA = timezone(timedelta(hours=8))   # 발리
KST = timezone(timedelta(hours=9))
YEAR = 2026
PAGE = "https://p829911.github.io/bali-trip-2026/"


def esc(s):
    return (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    b = line.encode("utf-8")
    out = []
    while len(b) > 74:
        cut = 74
        while (b[cut] & 0xC0) == 0x80:   # UTF-8 글자 중간에서 자르지 않기
            cut -= 1
        out.append(b[:cut].decode())
        b = b[cut:]
    out.append(b.decode())
    return "\r\n ".join(out)


def z(dt):
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def event(uid_src, start, end, title, desc="", loc="", geo=None, url=PAGE):
    uid = hashlib.sha1(uid_src.encode()).hexdigest()[:16] + "@bali-trip-2026"
    lines = ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{z(datetime.now(timezone.utc))}",
             f"DTSTART:{z(start)}", f"DTEND:{z(end)}", f"SUMMARY:{esc(title)}"]
    if desc:
        lines.append(f"DESCRIPTION:{esc(desc)}")
    if loc:
        lines.append(f"LOCATION:{esc(loc)}")
    if geo:
        lines.append(f"GEO:{geo[0]};{geo[1]}")
    lines += [f"URL:{url}", "END:VEVENT"]
    return lines


def build():
    d = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))
    places = {p["id"]: p for p in d["places"]}
    ev = []
    # 항공편 (출국은 한국 시각, 귀국은 발리 시각 출발)
    ev += event("KE431", datetime(YEAR, 12, 24, 16, 20, tzinfo=KST), datetime(YEAR, 12, 24, 22, 25, tzinfo=WITA),
                "✈️ KE431 인천 T2 → 발리 DPS", "16:20 인천 출발 → 22:25 발리 도착(현지)\n출발 3시간 전 공항 도착 · 여권·e-VoA·All Indonesia QR",
                "Incheon International Airport Terminal 2")
    ev += event("KE434", datetime(YEAR, 12, 28, 1, 20, tzinfo=WITA), datetime(YEAR, 12, 28, 9, 20, tzinfo=KST),
                "✈️ KE434 발리 DPS → 인천 T2", "01:20 발리 출발 → 09:20 인천 도착", "I Gusti Ngurah Rai International Airport")
    # 숙소 (종일 일정)
    ev += ["BEGIN:VEVENT", "UID:stay-indigo@bali-trip-2026", f"DTSTAMP:{z(datetime.now(timezone.utc))}",
           "DTSTART;VALUE=DATE:20261224", "DTEND;VALUE=DATE:20261227", f"SUMMARY:{esc('🏨 Hotel Indigo Seminyak (3박)')}",
           f"LOCATION:{esc(d['hotel']['addr'])}", f"URL:{PAGE}", "END:VEVENT"]
    ev += ["BEGIN:VEVENT", "UID:stay-jepun@bali-trip-2026", f"DTSTAMP:{z(datetime.now(timezone.utc))}",
           "DTSTART;VALUE=DATE:20261227", "DTEND;VALUE=DATE:20261228", f"SUMMARY:{esc('🏡 Jepun BnB (1박 · 짐 보관)')}",
           f"URL:{PAGE}", "END:VEVENT"]
    for day in d["days"]:
        mm, dd = map(int, day["label"].split()[0].split("/"))
        stops = day["stops"]
        times, off = [], 0   # 시각이 앞 일정보다 이르면 자정을 넘긴 것 → 다음 날
        for s in stops:
            h, m = map(int, s[0].split(":"))
            t = datetime(YEAR, mm, dd, h, m, tzinfo=WITA) + timedelta(days=off)
            if times and t < times[-1]:
                off += 1
                t += timedelta(days=1)
            times.append(t)
        for i, (hm, pid, text, move) in enumerate(stops):
            start = times[i]
            end = times[i + 1] if i + 1 < len(stops) else start + timedelta(hours=1)
            if end <= start:
                end = start + timedelta(minutes=30)
            p = places.get(pid, {})
            name = p.get("name", pid)
            desc = text + (f"\n이동: {move}" if move else "") + (f"\n{p['hours']}" if p.get("hours") else "")
            loc = name + (f", {p['addr']}" if p.get("addr") else "")
            geo = (p["lat"], p["lon"]) if "lat" in p else None
            ev += event(f"{day['id']}-{hm}-{pid}", start, end, name, desc, loc, geo, PAGE + f"#{day['id']}")
    cal = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//hero//bali-trip-2026//KO", "CALSCALE:GREGORIAN",
           "METHOD:PUBLISH", f"X-WR-CALNAME:{esc('발리 여행 12/24–28')}", "X-WR-TIMEZONE:Asia/Makassar",
           "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H", *ev, "END:VCALENDAR"]
    (ROOT / "bali.ics").write_text("\r\n".join(fold(l) for l in cal) + "\r\n", encoding="utf-8")
    return sum(1 for l in cal if l == "BEGIN:VEVENT")


if __name__ == "__main__":
    print("events", build())

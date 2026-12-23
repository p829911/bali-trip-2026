"""bali.ics → 승우 구글 계정의 전용 캘린더로 동기화. 다시 실행하면 갱신되고 중복은 생기지 않는다.
전용 캘린더(NAME)만 건드린다. 기본 캘린더는 수정하지 않는다."""
import os
import re
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

NAME = "발리 여행 12/24–28"


def when(params, v):
    if "VALUE=DATE" in params:
        return {"date": f"{v[:4]}-{v[4:6]}-{v[6:8]}"}
    return {"dateTime": f"{v[:4]}-{v[4:6]}-{v[6:8]}T{v[9:11]}:{v[11:13]}:{v[13:15]}Z", "timeZone": "Asia/Makassar"}


def unesc(s):
    return re.sub(r"\\(.)", lambda m: "\n" if m[1] in "nN" else m[1], s)


def parse():
    raw = (Path(__file__).parent / "bali.ics").read_bytes().decode("utf-8").replace("\r\n ", "")
    out = []
    for block in raw.split("BEGIN:VEVENT\r\n")[1:]:
        f = {}
        for line in block.split("END:VEVENT")[0].strip().split("\r\n"):
            k, v = line.split(":", 1)
            name, _, params = k.partition(";")
            f[name] = (params, v)
        e = {"iCalUID": f["UID"][1], "summary": unesc(f["SUMMARY"][1]), "start": when(*f["DTSTART"]), "end": when(*f["DTEND"])}
        if "DESCRIPTION" in f:
            e["description"] = unesc(f["DESCRIPTION"][1])
        if "LOCATION" in f:
            e["location"] = unesc(f["LOCATION"][1])
        out.append(e)
    return out


def main():
    c = Credentials.from_authorized_user_file(os.path.expanduser("~/.hermes/google_token.json"))
    if not c.valid:
        c.refresh(Request())
    s = build("calendar", "v3", credentials=c)
    cal = next((x["id"] for x in s.calendarList().list().execute()["items"]
                if x.get("summary") == NAME and x["accessRole"] == "owner"), None)
    if not cal:
        cal = s.calendars().insert(body={"summary": NAME, "timeZone": "Asia/Makassar"}).execute()["id"]
    s.calendarList().patch(calendarId=cal, body={"selected": True, "hidden": False}).execute()
    events = parse()
    for e in events:
        s.events().import_(calendarId=cal, body=e).execute()
    keep = {e["iCalUID"] for e in events}
    for x in s.events().list(calendarId=cal, maxResults=250).execute()["items"]:
        if x["iCalUID"] not in keep:
            s.events().delete(calendarId=cal, eventId=x["id"]).execute()
    got = s.events().list(calendarId=cal, maxResults=250, singleEvents=True, orderBy="startTime",
                          timeZone="Asia/Makassar").execute()["items"]
    print("source", len(events), "calendar", len(got))
    for x in got:
        print(x["start"].get("dateTime", x["start"].get("date"))[:16], x["summary"])


if __name__ == "__main__":
    main()

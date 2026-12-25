"""Writes sermons.json: the Scripture reference and series number for recent Harvest sermons.

Reads SermonAudio's API with the key in the SERMONAUDIO_API_KEY environment variable. The key is
only ever sent to SermonAudio and is never written to the output or the log.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API_URL = "https://api.sermonaudio.com/v2/node/sermons"
BROADCASTER = "harvest"
PAGES = 2  # 100 sermons each; the app lists the newest 100.
OUTPUT = "sermons.json"


def fetch_page(page, key, api_url=API_URL):
    query = urllib.parse.urlencode({
        "broadcasterID": BROADCASTER,
        "page": page,
        "pageSize": 100,
        "sortBy": "newest",
        "lite": "true",
        "liteBroadcaster": "true",
        "requireAudio": "true",
        "includeDrafts": "false",
        "includeScheduled": "false",
        "cache": "true",
    })
    request = urllib.request.Request(
        f"{api_url}?{query}",
        headers={"X-Api-Key": key, "Accept": "application/json", "User-Agent": "sermon-data/1.0"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def details(sermons, now):
    """Only published sermons, and only fields that are already public on SermonAudio."""
    result = {}
    for sermon in sermons:
        published = sermon.get("publishTimestamp")
        if not published or published > now:
            continue
        entry = {}
        scripture = (sermon.get("bibleText") or "").strip()
        if scripture:
            entry["scripture"] = scripture
        series_id = (sermon.get("series") or {}).get("seriesID")
        if series_id:
            entry["seriesID"] = series_id
        if entry:
            result[str(sermon["sermonID"])] = entry
    return result


def collect(key, api_url=API_URL):
    sermons = []
    for page in range(1, PAGES + 1):
        data = fetch_page(page, key, api_url)
        sermons += data["results"]
        if not data.get("next"):
            break
    return details(sermons, time.time())


def main(api_url=API_URL):
    key = os.environ.get("SERMONAUDIO_API_KEY", "").strip()
    if not key:
        print("::warning::Add the SERMONAUDIO_API_KEY secret to turn on sermon updates.")
        return 0

    try:
        sermons = collect(key, api_url)
    except urllib.error.HTTPError as error:
        print(f"::error::SermonAudio answered with status {error.code}. sermons.json was not changed.")
        return 1
    except (OSError, ValueError, KeyError) as error:
        print(f"::error::Couldn't read SermonAudio ({type(error).__name__}). sermons.json was not changed.")
        return 1

    if not sermons:
        print("::error::SermonAudio returned no sermons. sermons.json was not changed.")
        return 1

    with open(OUTPUT, "w", encoding="utf-8") as file:
        json.dump({"sermons": sermons}, file, ensure_ascii=False, indent=1, sort_keys=True)
        file.write("\n")
    print(f"Saved details for {len(sermons)} sermons.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Téléchargements : paquet Yak (installations) et Releases GitHub (objets, .gsm Rivage).

    python3 tools/stats.py
"""
import json
from urllib.request import Request, urlopen

REPO = "hubbokobza-lab/gdl-rhino"


def get(url):
    return json.load(urlopen(Request(url, headers={"User-Agent": "gdl-rhino-stats"}), timeout=20))


p = get("https://yak.rhino3d.com/packages/gdl-rhino")
print("Paquet Rhino (yak) %s : %d téléchargements" % (p["version"], p["download_count"]))
for r in get("https://api.github.com/repos/%s/releases?per_page=100" % REPO):
    print("\nRelease %s" % r["tag_name"])
    for a in r["assets"]:
        print("  %-22s %5d" % (a["name"], a["download_count"]))

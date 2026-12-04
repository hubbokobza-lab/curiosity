"""Téléchargements : paquet Yak (installations) et Releases GitHub (objets, .gsm Rivage).

    python3 tools/stats.py
"""
import json
from urllib.request import Request, urlopen

REPO = "hubbokobza-lab/curiosity"


def get(url):
    return json.load(urlopen(Request(url, headers={"User-Agent": "curiosity-stats"}), timeout=20))


for nom in ("curiosity", "rhinotheque", "gdl-rhino"):  # anciens noms : rhinotheque (0.2), gdl-rhino (0.1)
    try:
        p = get("https://yak.rhino3d.com/packages/" + nom)
        print("Paquet Rhino %s %s : %d téléchargements" % (nom, p["version"], p["download_count"]))
    except Exception as ex:
        print("Paquet Rhino %s : %s" % (nom, ex))
for r in get("https://api.github.com/repos/%s/releases?per_page=100" % REPO):
    print("\nRelease %s" % r["tag_name"])
    for a in r["assets"]:
        print("  %-22s %5d" % (a["name"], a["download_count"]))

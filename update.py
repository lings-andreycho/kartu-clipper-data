#!/usr/bin/env python3
"""Server update Kartu Clipper: tarik YT+TT publik 5 clipper -> data.json.
Jalan di GitHub Actions tiap jam, tanpa agent. IG dipertahankan dari data lama."""
import json, datetime
from pathlib import Path
from update_views import fetch_public

HERE = Path(__file__).resolve().parent
CLIPPERS = {
    "ROBIN": {"niche": "Podcast", "TT": "https://www.tiktok.com/@theprime.pod",
              "IG": "https://www.instagram.com/theprime.pod",
              "YT": "https://www.youtube.com/@theprime_pod/shorts"},
    "UTA": {"niche": "Musik", "TT": "https://www.tiktok.com/@lings.soniq",
            "IG": "https://www.instagram.com/lings.soniq",
            "YT": "https://www.youtube.com/@lings_soniq/shorts",
            "FB": "https://www.facebook.com/sakhakopi0/"},
    "PERONA": {"niche": "Gaming", "TT": "https://www.tiktok.com/@perona_gaming",
               "IG": "https://www.instagram.com/perona.gaming/",
               "YT": "https://www.youtube.com/@Perona_Gaming/shorts"},
    "VIOLA": {"niche": "Finansial/Trading", "TT": "https://www.tiktok.com/@viola_finance_clip",
              "IG": "https://www.instagram.com/viola_finance_clip/",
              "YT": "https://www.youtube.com/@viola_finance_clip/shorts"},
    "PUDDING": {"niche": "Business/Lifestyle", "TT": "https://www.tiktok.com/@growwithcharlotte_",
                "IG": "https://www.instagram.com/growwithcharlotte_/",
                "YT": "https://www.youtube.com/@SakhaKopi-p6r3e/shorts"},
}

def main():
    old = {}
    p = HERE / "data.json"
    if p.exists():
        try: old = json.loads(p.read_text())
        except Exception: old = {}
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    out = {"updated": now.strftime("%d %b %Y, %H.%M WIB"), "clippers": {}}
    for name, c in CLIPPERS.items():
        entry = {"niche": c["niche"],
                 "links": {k: v for k, v in c.items() if k != "niche"},
                 "platforms": {},
                 "ig": old.get("clippers", {}).get(name, {}).get("ig", {"count": 0, "titles": []})}
        for plat in ["YT", "TT"]:
            try:
                r = fetch_public(c[plat])
                prev = old.get("clippers", {}).get(name, {}).get("platforms", {}).get(plat)
                if r["total_video"] and r["total_views"] == 0 and prev and prev.get("total_views"):
                    lama = {v["judul"]: v["views"] for v in prev.get("video", [])}
                    for v in r["video"]:
                        if v["views"] is None:
                            v["views"] = lama.get(v["judul"])
                    r["total_views"] = sum(v["views"] or 0 for v in r["video"])
                    if r["total_views"] == 0:
                        r = prev
                entry["platforms"][plat] = r
                print(name, plat, r["total_video"], r["total_views"], flush=True)
            except Exception as e:
                prev = old.get("clippers", {}).get(name, {}).get("platforms", {}).get(plat)
                entry["platforms"][plat] = prev if prev and "error" not in prev else {
                    "error": str(e)[:200], "total_video": 0, "total_views": 0, "video": []}
                print(name, plat, "GAGAL, data lama dipertahankan", flush=True)
        out["clippers"][name] = entry
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("saved")

if __name__ == "__main__":
    main()

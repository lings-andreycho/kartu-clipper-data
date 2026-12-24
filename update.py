#!/usr/bin/env python3
"""Server update Kartu Clipper: tarik YT+TT publik 5 clipper -> data.json.
Jalan di GitHub Actions tiap jam, tanpa agent. IG dipertahankan dari data lama."""
import json, datetime, re, html as htmlmod, subprocess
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

IG_RENTRY = {"ROBIN": "https://rentry.co/p27czcob",
             "PUDDING": "https://rentry.co/gbgz7mpi",
             "VIOLA": "https://rentry.co/qh64mb4t",
             "PERONA": "https://rentry.co/vctbamrc",
             "UTA": "https://rentry.co/dw2sw42r"}

def fetch_ig_rentry(url):
    page = subprocess.run(["curl", "-sk", "--retry", "3", url],
                          capture_output=True, text=True, timeout=60).stdout
    if not page:
        raise ValueError("rentry tidak kebaca")
    page = re.sub(r'<a [^>]*>(.*?)</a>', r'\1', page, flags=re.S)
    page = htmlmod.unescape(page)
    data = None
    dec = json.JSONDecoder(strict=False)
    for m in re.finditer(r'\{"nama"', page):
        try:
            cand, _ = dec.raw_decode(page[m.start():])
        except Exception:
            continue
        if data is None or len(cand.get("reels", [])) > len(data.get("reels", [])):
            data = cand
    if data is None:
        raise ValueError("JSON IG tidak ketemu di rentry")
    reels = [{"judul": r.get("judul", ""), "views": int(r.get("views") or 0)}
             for r in data.get("reels", [])]
    return {"count": len(reels), "titles": [r["judul"] for r in reels], "reels": reels}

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
        if name in IG_RENTRY:
            try:
                entry["ig"] = fetch_ig_rentry(IG_RENTRY[name])
                print(name, "IG", entry["ig"]["count"],
                      sum(r["views"] for r in entry["ig"]["reels"]), flush=True)
            except Exception as e:
                print(name, "IG GAGAL, data lama dipertahankan", e, flush=True)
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

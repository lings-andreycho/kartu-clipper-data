#!/usr/bin/env python3
"""Update views + total video clipper otomatis dari internet, gratis, TANPA login.

Sumber: halaman publik channel/akun via yt-dlp (tanpa cookies, tanpa password).
Yang diupdate di data.json per platform:
  - total_video        (jumlah video publik yang terbaca)
  - total_views        (jumlah view_count video yang terbaca)
  - kumulatif          (teks report, dibuat ulang dari dua angka di atas)
  - views_hari_ini     (selisih total_views vs snapshot hari sebelumnya;
                        hari pertama = kosong, karena belum ada pembanding)

Batas jujur:
  - Butuh URL publik channel/akun di channels.json. Tanpa URL, platform dilewati
    dan data manual dipertahankan.
  - YouTube publik: paling bisa diandalkan.
  - TikTok publik: kadang bisa, kadang kena CAPTCHA/blokir -> gagal = data manual tetap.
  - Instagram/Facebook publik: umumnya wajib login / diblokir untuk akses anonim,
    jadi sering gagal. Program TIDAK login dan TIDAK memakai cookies demi keamanan akun.
  - Angka = video publik yang terbaca yt-dlp saat itu; video private/unlisted tidak ikut.
  - "Views hari ini" baru akurat mulai hari kedua (butuh snapshot kemarin).

Contoh:
    python3 update_views.py                 # update data.json dari channels.json
    python3 update_views.py --dry-run       # cek saja, tidak menulis
    python3 report_clipper.py data.json -o laporan.md
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from report_clipper import fmt_angka  # noqa: E402


def ytdlp_cmd() -> list[str] | None:
    env = os.environ.get("YTDLP")
    if env:
        return env.split()
    if shutil.which("yt-dlp"):
        return ["yt-dlp"]
    venv_py = Path.home() / "workspace/tools/media-venv/bin/python"
    if venv_py.exists():
        return [str(venv_py), "-m", "yt_dlp"]
    return None


def _flatten_entries(node, out: list[dict]) -> None:
    if isinstance(node, dict):
        entries = node.get("entries")
        if isinstance(entries, list):
            for e in entries:
                _flatten_entries(e, out)
        elif node.get("id") or node.get("title"):
            out.append(node)
    elif isinstance(node, list):
        for e in node:
            _flatten_entries(e, out)


def parse_channel_json(payload: dict) -> dict:
    """Dari JSON yt-dlp -> {total_video, total_views, video:[{judul,views}]}."""
    raw: list[dict] = []
    _flatten_entries(payload, raw)
    seen, videos = set(), []
    for e in raw:
        vid = e.get("id") or e.get("url") or e.get("title")
        if vid in seen:
            continue
        seen.add(vid)
        views = e.get("view_count")
        videos.append({
            "judul": e.get("title") or str(vid),
            "views": int(views) if isinstance(views, (int, float)) else None,
        })
    total_views = sum(v["views"] for v in videos if v["views"] is not None)
    videos.sort(key=lambda v: v["views"] or 0, reverse=True)
    return {"total_video": len(videos), "total_views": total_views, "video": videos}


def fetch_public(url: str, runner=subprocess.run) -> dict:
    cmd = ytdlp_cmd()
    if not cmd:
        raise RuntimeError("yt-dlp tidak ditemukan")
    # Tanpa --cookies / login apa pun: publik saja.
    # --no-check-certificates: proxy VM Vivi memakai sertifikat self-signed sehingga
    # verifikasi SSL gagal; aman di sini karena tidak ada login/cookies/data rahasia,
    # hanya membaca angka publik. Hapus flag ini bila jaringan sudah normal.
    base = cmd + ["--no-check-certificates", "--no-warnings", "--skip-download"]
    proc = runner(
        base + ["--dump-single-json", "--flat-playlist", url],
        capture_output=True, text=True, timeout=180,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "gagal").strip().splitlines()
        raise RuntimeError(err[-1][:200] if err else "gagal")
    hasil = parse_channel_json(json.loads(proc.stdout))
    # YouTube Shorts/channel flat-playlist sering TIDAK membawa view_count
    # (terbukti Robin @theprime_pod: 15 video, semua view_count kosong -> total 0
    # padahal live 1.251). Kalau semua views kosong, ekstrak ulang per video
    # (--dump-json tanpa --flat-playlist) supaya views-nya nyata, bukan 0 palsu.
    if hasil["total_video"] and all(v["views"] is None for v in hasil["video"]):
        deep = runner(
            base + ["--dump-json", url],
            capture_output=True, text=True, timeout=600,
        )
        if deep.returncode == 0 and deep.stdout.strip():
            entries = [json.loads(line) for line in deep.stdout.splitlines() if line.strip()]
            dalam = parse_channel_json({"entries": entries})
            if dalam["total_video"]:
                return dalam
    return hasil


def update_data(data: dict, channels: dict, snapshot: dict, today: str,
                fetcher=fetch_public) -> tuple[dict, dict, list[str]]:
    """Update data in-place. Return (data, snapshot_baru, log)."""
    log: list[str] = []
    snap = dict(snapshot)
    for clipper in data.get("clipper", []):
        nama = str(clipper.get("nama", "")).upper()
        urls = (channels.get(nama) or {})
        for plat in clipper.get("platform", []):
            pnama = plat.get("nama", "")
            cfg = urls.get(pnama) or {}
            url = cfg.get("url") if isinstance(cfg, dict) else cfg
            key = f"{nama}/{pnama}"
            if not url:
                log.append(f"{key}: SKIP url kosong di channels.json, data manual dipertahankan")
                continue
            try:
                hasil = fetcher(url)
            except Exception as exc:  # blokir/CAPTCHA/login-wall: jangan rusak data manual
                log.append(f"{key}: GAGAL ({exc}), data manual dipertahankan")
                continue
            satuan = (cfg.get("satuan") if isinstance(cfg, dict) else None) or "video"
            plat["total_video"] = hasil["total_video"]
            plat["total_views"] = hasil["total_views"]
            plat["kumulatif"] = (
                f"{fmt_angka(hasil['total_video'])} {satuan} | "
                f"total views {fmt_angka(hasil['total_views'])}"
            )
            kemarin = (snap.get(key) or {})
            if kemarin.get("tanggal") and kemarin["tanggal"] < today \
                    and isinstance(kemarin.get("total_views"), (int, float)):
                plat["views_hari_ini"] = max(hasil["total_views"] - int(kemarin["total_views"]), 0)
            else:
                plat["views_hari_ini"] = None  # hari pertama: belum ada pembanding
            snap[key] = {"tanggal": today, "total_views": hasil["total_views"],
                         "total_video": hasil["total_video"]}
            log.append(f"{key}: OK total_video={hasil['total_video']} total_views={hasil['total_views']}")
    return data, snap, log


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Update views + total video clipper dari internet (publik, tanpa login).")
    ap.add_argument("--data", default=str(HERE / "data.json"))
    ap.add_argument("--channels", default=str(HERE / "channels.json"))
    ap.add_argument("--snapshot", default=str(HERE / "snapshot.json"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    channels = json.loads(Path(args.channels).read_text(encoding="utf-8")) if Path(args.channels).exists() else {}
    snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8")) if Path(args.snapshot).exists() else {}
    today = datetime.date.today().isoformat()

    data, snap, log = update_data(data, channels, snapshot, today)
    print("\n".join(log))
    if args.dry_run:
        print("(dry-run, tidak menulis file)")
        return 0
    Path(args.data).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    Path(args.snapshot).write_text(json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Terupdate: {args.data} + {args.snapshot}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Report otomatis clipper Squad (Robin, Yamato, Perona).

Input : JSON (lihat data.json / README.md)
Output: Markdown dengan format report manual abang.

Tidak mengakses akun apa pun. Data diisi manual / dari sumber lain,
program ini hanya merender + menghitung "kurang" menuju ambang view.

Contoh:
    python3 report_clipper.py data.json
    python3 report_clipper.py data.json -o laporan.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CLIPPERS = ("ROBIN", "YAMATO", "PERONA")


def fmt_angka(n) -> str:
    """1234 -> '1.234' (format Indonesia). None/kosong -> 'kosong'."""
    if n is None or n == "":
        return "kosong"
    if isinstance(n, bool):
        return str(n)
    if isinstance(n, (int, float)):
        return f"{int(n):,}".replace(",", ".")
    return str(n)


def _val(v) -> str:
    if v is None or v == "":
        return "kosong"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return fmt_angka(v)
    return str(v)


def render_platform(p: dict) -> list[str]:
    nama = p.get("nama", "Platform")
    posting = _val(p.get("posting"))
    views = _val(p.get("views_hari_ini"))
    lines = [f"- {nama}: posting {posting} | views hari ini {views}"]
    kumulatif = p.get("kumulatif")
    if kumulatif:
        lines.append(f"  Kumulatif: {kumulatif}")
    return lines


def render_klip(klip_list: list[dict]) -> list[str]:
    if not klip_list:
        return []
    lines = [f"{len(klip_list)} klip teratas mendekati ambang:"]
    for i, k in enumerate(klip_list, 1):
        judul = k.get("judul", f"Klip {i}")
        views, ambang = k.get("views"), k.get("ambang")
        if isinstance(views, (int, float)) and isinstance(ambang, (int, float)):
            kurang = max(int(ambang) - int(views), 0)
            lines.append(
                f"{i}. {judul} — {fmt_angka(views)}/{fmt_angka(ambang)}"
                f" | kurang {fmt_angka(kurang)}"
            )
        else:
            lines.append(f"{i}. {judul} — {_val(views)}/{_val(ambang)} | kurang kosong")
    return lines


def render_clipper(c: dict, tanggal: str) -> str:
    nama = str(c.get("nama", "")).upper()
    lines = [f"**{nama} — {tanggal}**"]
    for p in c.get("platform", []):
        lines += render_platform(p)
    submit = c.get("submit")
    if submit is not None:
        lines.append(
            "Submit: Pending {p} | Approved {a} | Rejected {r}".format(
                p=_val(submit.get("pending")),
                a=_val(submit.get("approved")),
                r=_val(submit.get("rejected")),
            )
        )
    lines += render_klip(c.get("klip_teratas", []))
    if "uang_masuk_hari_ini" in c:
        lines.append(f"Uang masuk hari ini: {_val(c['uang_masuk_hari_ini'])}")
    if c.get("kendala"):
        lines.append(f"Kendala: {c['kendala']}")
    if c.get("rencana_besok"):
        lines.append(f"Rencana besok: {c['rencana_besok']}")
    return "\n".join(lines)


def render_report(data: dict) -> str:
    tanggal = data.get("tanggal", "")
    if not tanggal:
        raise ValueError("JSON wajib punya field 'tanggal'")
    clippers = data.get("clipper") or data.get("anggota") or []
    if not clippers:
        raise ValueError("JSON wajib punya daftar 'clipper' (Robin, Yamato, Perona)")
    # Urutan tetap Robin, Yamato, Perona; nama lain ditolak biar tidak nyampur Squad lain.
    by_name = {}
    for c in clippers:
        nama = str(c.get("nama", "")).upper()
        if nama not in CLIPPERS:
            raise ValueError(f"Bukan clipper: {nama or '(tanpa nama)'} — hanya {', '.join(CLIPPERS)}")
        by_name[nama] = c
    blocks = [render_clipper(by_name[n], tanggal) for n in CLIPPERS if n in by_name]
    return "\n\n".join(blocks) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Render report clipper Squad dari JSON ke Markdown.")
    ap.add_argument("input", help="file JSON input")
    ap.add_argument("-o", "--output", help="file Markdown output (default: stdout)")
    args = ap.parse_args(argv)
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    md = render_report(data)
    if args.output:
        Path(args.output).write_text(md, encoding="utf-8")
        print(f"Tertulis: {args.output}")
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

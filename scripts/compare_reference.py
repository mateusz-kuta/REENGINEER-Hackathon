#!/usr/bin/env python3
"""
Porównanie wyników silnika z wynikami referencyjnymi (golden-tests/*_wyniki_referencyjne.csv).

  python3 scripts/compare_reference.py golden-tests/S_wdrozenie_crm.xml golden-tests/S_wyniki_referencyjne.csv
  python3 scripts/compare_reference.py M.xml M_wyniki_referencyjne.csv [--zlota zlotaM.csv] [--jvm-offset 1]

Porównuje po `id` (= UID zadania): start, koniec, krytyczne, czas_trwania_dni, praca_h, koszt.
Wynik: tabela zgodności (do docs/comparison-report.md) i lista rozbieżności.
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from plengine import H, load_mspdi          # noqa: E402
from plengine.workcalendar import WORK_DAY  # noqa: E402


def stamp(ms: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def read_reference(path: str) -> list:
    with open(path, encoding="utf-8-sig", newline="") as f:   # plik ma BOM
        return [r for r in csv.DictReader(f, delimiter=";") if r.get("id")]


def read_zlota(path: str) -> dict:
    """Podsumowanie projektu z eksportu ProjectLibre (zlota*.csv): start, koniec, praca, koszt."""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    out = {}
    m = re.search(r'Start,,"([^"]+)",Finish,"([^"]+)"', text)
    if m:
        out["start"], out["koniec"] = m.group(1), m.group(2)
    m = re.search(r'Work,*\s*\nScheduled,,"?([\d,\.]+) hours', text)
    if m:
        out["praca_h"] = float(m.group(1).replace(",", ""))
    m = re.search(r"Costs,*\s*\nScheduled,,\$([\d,\.]+)", text)
    if m:
        out["koszt"] = float(m.group(1).replace(",", ""))
    m = re.search(r"Scheduled,,([\d,\.]+) days", text)
    if m:
        out["dni"] = float(m.group(1).replace(",", ""))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("xml")
    ap.add_argument("reference_csv", nargs="?", help="pominięty dla L (brak wyników per zadanie)")
    ap.add_argument("--zlota", help="zlota*.csv z podsumowaniem projektu")
    ap.add_argument("--jvm-offset", type=float, default=0.0)
    ap.add_argument("--no-quirks", action="store_true")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args(argv)

    p = load_mspdi(a.xml, faithful=not a.no_quirks, jvm_utc_offset_hours=a.jvm_offset)
    p.calculate()
    ref = read_reference(a.reference_csv) if a.reference_csv else []

    fields = ["start", "koniec", "krytyczne", "czas_trwania_dni", "praca_h", "koszt"]
    ok = {f: 0 for f in fields}
    diffs = []
    for r in ref:
        t = p.tasks.get(r["id"])
        if t is None:
            diffs.append((r["id"], r["nazwa"], "zadanie", "jest w referencji", "brak w silniku"))
            continue
        got = {
            "start": stamp(t.es),
            "koniec": stamp(t.ef),
            "krytyczne": str(t.critical),
            "czas_trwania_dni": f"{t.duration / WORK_DAY:.1f}",
            "praca_h": f"{t.work / H:.1f}",
            "koszt": f"{t.cost:.1f}",
        }
        exp = {
            "start": r["start"], "koniec": r["koniec"], "krytyczne": r["krytyczne"],
            "czas_trwania_dni": f"{float(r['czas_trwania_dni']):.1f}",
            "praca_h": f"{float(r['praca_h']):.1f}", "koszt": f"{float(r['koszt']):.1f}",
        }
        # Referencja podaje pracę/koszt 0 dla zadań bez zasobów (nie liczy Unassigned): porównujemy
        # to osobno, bo projektowa suma pracy (zlota*.csv) zawiera Unassigned (G-05).
        if not t.assignments:
            got["praca_h"] = "0.0"
        for f in fields:
            if got[f] == exp[f]:
                ok[f] += 1
            else:
                diffs.append((r["id"], r["nazwa"], f, exp[f], got[f]))

    n = len(ref)
    print(f"Projekt: {os.path.basename(a.xml)}   zadań w referencji: {n}")
    print("Zgodność: " + "  ".join(f"{f}={ok[f]}/{n}" for f in fields))

    summary_ok = None
    if a.zlota:
        z = read_zlota(a.zlota)
        first = min(t.es for t in p.tasks.values() if t.es)
        days = p.calendar.compare(p.end, first) / WORK_DAY
        mine = {"praca_h": round(p.total_work / H, 1), "koszt": round(p.total_cost, 2),
                "dni": round(days, 1)}
        print("Podsumowanie projektu (zlota*.csv) – oczekiwane vs silnik:")
        summary_ok = True
        for key, label in (("dni", "czas trwania [dni]"), ("praca_h", "praca [h]"), ("koszt", "koszt")):
            same = z.get(key) is not None and abs(z[key] - mine[key]) < 0.05
            summary_ok &= same
            print(f"   {label:20s} {z.get(key)!s:>10} vs {mine[key]!s:>10}   {'OK' if same else 'RÓŻNICA'}")
        print(f"   start/koniec oczekiwane: {z.get('start')} .. {z.get('koniec')}")
        print(f"   start/koniec silnik:     {stamp(first)} .. {stamp(p.end)}")

    if diffs:
        print(f"\nROZBIEŻNOŚCI ({len(diffs)}):")
        print("id | nazwa | pole | oczekiwane | silnik")
        for d in diffs:
            print(" | ".join(map(str, d)))
    else:
        print("\nBRAK ROZBIEŻNOŚCI.")
    for w in p.warnings:
        print("OSTRZEŻENIE:", w)
    return 1 if (diffs or summary_ok is False) else 0


if __name__ == "__main__":
    raise SystemExit(main())

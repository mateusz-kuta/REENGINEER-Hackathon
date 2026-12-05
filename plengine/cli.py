"""Wiersz poleceń:  python -m plengine projekt.xml [-o wynik.csv] [--summary]"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET

from .export import project_summary, reference_csv, to_csv
from .mspdi import load


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="plengine", description="Przelicz harmonogram MSPDI jak ProjectLibre 1.9.8")
    ap.add_argument("xml", help="plik MSPDI (.xml)")
    ap.add_argument("-o", "--output", help="plik CSV (domyślnie stdout)")
    ap.add_argument("--format", choices=["default", "reference"], default="default",
                    help="reference = format plików *_wyniki_referencyjne.csv (; BOM CRLF, wbs, poprzedniki)")
    ap.add_argument("--summary", action="store_true", help="wypisz też podsumowanie projektu (stderr)")
    ap.add_argument("--jvm-offset", type=float, default=0.0, metavar="H",
                    help="strefa maszyny, na której powstał golden CSV, w godzinach względem UTC "
                         "(np. 1 dla Europe/Warsaw zimą). Przy ≠0 święta są ignorowane jak w G-02. Domyślnie 0")
    ap.add_argument("--no-quirks", action="store_true",
                    help="kalendarze pochodne dziedziczą święta z bazy (NIE jak oryginał; domyślnie wiernie)")
    ap.add_argument("--no-honor-required", action="store_true",
                    help="honorRequiredDates=false: ograniczenia 'nie później niż' nie cofają zadań przed poprzedników")
    a = ap.parse_args(argv)

    try:
        p = load(a.xml, faithful=not a.no_quirks, jvm_utc_offset_hours=a.jvm_offset,
                 honor_required_dates=not a.no_honor_required)
        p.calculate()
    except FileNotFoundError:
        print(f"BŁĄD: nie znaleziono pliku: {a.xml}", file=sys.stderr)
        return 2
    except OSError as e:                                   # katalog zamiast pliku, brak uprawnień itp.
        print(f"BŁĄD: nie można odczytać {a.xml}: {e.strerror or e}", file=sys.stderr)
        return 2
    except ET.ParseError as e:
        print(f"BŁĄD: to nie jest poprawny plik XML ({a.xml}): {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"BŁĄD: {e}", file=sys.stderr)
        return 2
    csv_text = reference_csv(p) if a.format == "reference" else to_csv(p)
    if a.output:
        with open(a.output, "w", encoding="utf-8", newline="") as f:
            f.write(csv_text)
    else:
        sys.stdout.write(csv_text)
    for w in p.warnings:
        print(f"OSTRZEŻENIE: {w}", file=sys.stderr)
    if a.summary:
        print(json.dumps(project_summary(p), ensure_ascii=False, indent=2), file=sys.stderr)
    return 0

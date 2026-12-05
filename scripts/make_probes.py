#!/usr/bin/env python3
"""
Generator SOND: małych projektów MSPDI, z których każdy zadaje jedno pytanie o regułę, której NIE potwierdzają złote dane S/M/L.
Dla każdej sondy powstają:
    probes/NN_nazwa.xml            projekt do otwarcia w PRAWDZIWYM ProjectLibre 1.9.8
    probes/NN_nazwa.predicted.csv  co na to mówi SILNIK (format jak S_wyniki_referencyjne.csv)
    probes/README.md               pytania, przewidywania do porównania na oko i instrukcja

    python3 scripts/make_probes.py            # zapisuje do ./probes
    python3 scripts/make_probes.py -o inny_katalog
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from plengine import Calendar, Dep, Project, reference_csv, utc          # noqa: E402
from plengine.mspdi_writer import _ordered, to_mspdi                      # noqa: E402
from plengine.workcalendar import H, fmt                                  # noqa: E402

D = 8 * H
START = utc(2026, 3, 2) + 8 * H                                           # poniedziałek 2026-03-02 08:00 (jak w S i M)
STD = Calendar.standard()


def at(y, m, d, hh=8, mm=0):
    return utc(y, m, d) + hh * H + mm * 60_000


def six_day(name="6-dniowy"):
    day = [(8 * H, 12 * H), (13 * H, 17 * H)]
    return Calendar({d: list(day) for d in range(1, 7)}, {}, name)


def std_with(holidays, name):
    return Calendar.standard(holidays=holidays, name=name)


# --------------------------------------------------------------------------- sondy
# Każda: (nazwa, pytanie, [(uid, co obserwować)], funkcja budująca Project). UID = pozycja w kolejności drzewa (1..n).
PROBES = []


def probe(name, question, watch):
    def deco(fn):
        PROBES.append((name, question, watch, fn))
        return fn
    return deco


@probe("sf_podstawowe",
       "SF (start-do-końca): czy następnik z SF kończy się nie wcześniej niż START poprzednika, i czy to cofa jego start PRZED start projektu? "
       "(brak SF w danych złotych)", [("2", "start"), ("2", "koniec"), ("4", "start"), ("4", "koniec")])
def _(): 
    p = Project(START, STD)
    p.add_task("1", 3 * D, [], name="Poprzednik 3d")
    p.add_task("2", 2 * D, [Dep("1", "SF", 0)], name="Następnik SF+0")
    p.add_task("3", 3 * D, [], name="Poprzednik 3d (b)")
    p.add_task("4", 2 * D, [Dep("3", "SF", D)], name="Następnik SF+1d")
    return p


@probe("ss_poprzednik_dluzszy",
       "KRYTYCZNOŚĆ przy SS: A(5d) -SS-> B(1d); A wyznacza koniec projektu. Czy A jest krytyczne? "
       "Silnik: NIE (LF=tydzień po końcu, zapas 32 h, nic krytycznego). Klasyczne CPM/MS Project: TAK.",
       [("1", "krytyczne"), ("2", "krytyczne"), ("1", "start"), ("2", "start")])
def _():
    p = Project(START, STD)
    p.add_task("1", 5 * D, [], name="A 5d")
    p.add_task("2", D, [Dep("1", "SS", 0)], name="B 1d, SS z A")
    return p


@probe("ss_z_lagiem_krytycznosc",
       "To samo co wyżej, ale SS+1d (A 5d, B 1d). Czy A jest krytyczne?",
       [("1", "krytyczne"), ("2", "krytyczne"), ("2", "start")])
def _():
    p = Project(START, STD)
    p.add_task("1", 5 * D, [], name="A 5d")
    p.add_task("2", D, [Dep("1", "SS", D)], name="B 1d, SS+1d z A")
    return p


@probe("ff_nastepnik_dluzszy",
       "FF z DŁUŻSZYM następnikiem: E(1d) -FF-> F(5d). Gdzie ProjectLibre stawia START F (silnik: koniec E minus 5 dni = PRZED start projektu)?",
       [("2", "start"), ("2", "koniec"), ("1", "krytyczne"), ("2", "krytyczne")])
def _():
    p = Project(START, STD)
    p.add_task("1", D, [], name="E 1d")
    p.add_task("2", 5 * D, [Dep("1", "FF", 0)], name="F 5d, FF z E")
    return p


@probe("ograniczenia_mso_mfo",
       "MSO i MFO: data PÓŹNIEJSZA od wynikającej z powiązań (B) i WCZEŚNIEJSZA (C, konflikt z powiązaniem). Co wygrywa?",
       [("2", "start"), ("2", "koniec"), ("3", "start"), ("3", "koniec"), ("5", "start"), ("5", "koniec"), ("6", "start"), ("6", "koniec")])
def _():
    p = Project(START, STD)
    p.add_task("1", 2 * D, [], name="A 2d")
    p.add_task("2", D, [Dep("1", "FS", 0)], constraint="MSO", date=at(2026, 3, 12), name="B MSO czw 12.03 (później)")
    p.add_task("3", D, [Dep("1", "FS", 0)], constraint="MSO", date=at(2026, 3, 3), name="C MSO wt 03.03 (wcześniej niż powiązanie)")
    p.add_task("4", 2 * D, [], name="A2 2d")
    p.add_task("5", D, [Dep("4", "FS", 0)], constraint="MFO", date=at(2026, 3, 13, 17), name="D MFO pt 13.03 17:00 (później)")
    p.add_task("6", D, [Dep("4", "FS", 0)], constraint="MFO", date=at(2026, 3, 3, 17), name="E MFO wt 03.03 17:00 (wcześniej)")
    return p


@probe("ograniczenia_snlt_fnlt",
       "SNLT i FNLT ('nie później niż'): data PÓŹNIEJSZA niż powiązanie (powinno nie działać) i WCZEŚNIEJSZA (G-15: cofa zadanie przed poprzednika?).",
       [("2", "start"), ("3", "start"), ("3", "koniec"), ("5", "koniec"), ("6", "start"), ("6", "koniec")])
def _():
    p = Project(START, STD)
    p.add_task("1", 3 * D, [], name="A 3d")
    p.add_task("2", D, [Dep("1", "FS", 0)], constraint="SNLT", date=at(2026, 3, 13), name="B SNLT pt 13.03 (później)")
    p.add_task("3", D, [Dep("1", "FS", 0)], constraint="SNLT", date=at(2026, 3, 3), name="C SNLT wt 03.03 (wcześniej niż powiązanie)")
    p.add_task("4", 3 * D, [], name="A2 3d")
    p.add_task("5", D, [Dep("4", "FS", 0)], constraint="FNLT", date=at(2026, 3, 13, 17), name="D FNLT pt 13.03 (później)")
    p.add_task("6", D, [Dep("4", "FS", 0)], constraint="FNLT", date=at(2026, 3, 3, 17), name="E FNLT wt 03.03 17:00 (wcześniej)")
    return p


@probe("ograniczenia_fnet",
       "FNET: koniec nie wcześniej niż data. B(2d) z FNET pt 13.03 17:00 (przesuwa start do przodu?) i C z FNET we wcześniej niż wynika z powiązań.",
       [("2", "start"), ("2", "koniec"), ("3", "start"), ("3", "koniec")])
def _():
    p = Project(START, STD)
    p.add_task("1", D, [], name="A 1d")
    p.add_task("2", 2 * D, [Dep("1", "FS", 0)], constraint="FNET", date=at(2026, 3, 13, 17), name="B FNET pt 13.03 17:00")
    p.add_task("3", 2 * D, [Dep("1", "FS", 0)], constraint="FNET", date=at(2026, 3, 4, 17), name="C FNET śr 04.03 (wcześniej)")
    return p


@probe("alap",
       "ALAP: B(2d) bez poprzedników, ale jest poprzednikiem D, który czeka na długie A(5d). Czy B ląduje tuż przed D (trzeci przebieg)?",
       [("2", "start"), ("2", "koniec"), ("3", "start")])
def _():
    p = Project(START, STD)
    p.add_task("1", 5 * D, [], name="A 5d")
    p.add_task("2", 2 * D, [], constraint="ALAP", name="B 2d ALAP")
    p.add_task("3", D, [Dep("1", "FS", 0), Dep("2", "FS", 0)], name="D po A i B")
    return p


@probe("snet_weekend_i_kamienie",
       "Zadania/kamienie milowe z SNET w SOBOTĘ (czas wolny) i kamień milowy zaraz po zadaniu (zero-czasowe add na granicy). "
       "Czy daty zostają surowe (G-17), czy są dosuwane do poniedziałku?",
       [("1", "start"), ("1", "koniec"), ("2", "start"), ("2", "koniec"), ("4", "start"), ("5", "start")])
def _():
    p = Project(START, STD)
    p.add_task("1", D, [], constraint="SNET", date=at(2026, 3, 7, 10), name="A 1d SNET sob 07.03 10:00")
    p.add_task("2", 0, [], constraint="SNET", date=at(2026, 3, 7, 10), name="K kamień SNET sob 10:00")
    p.add_task("3", D, [], name="B 1d")
    p.add_task("4", 0, [Dep("3", "FS", 0)], name="K po B (pon 17:00)")
    p.add_task("5", D, [Dep("4", "FS", 0)], name="C po kamieniu")
    return p


@probe("kalendarze_mieszane",
       "Różne kalendarze zadań. (1->2) A w 6-dniowym -> B w standardowym, lag 0: czy B dostaje start w SOBOTĘ? "
       "(silnik: tak, sob 07.03 08:00, mimo że jego kalendarz nie pracuje). (3->4) lag 1d liczony w kalendarzu POPRZEDNIKA.",
       [("2", "start"), ("2", "koniec"), ("4", "start"), ("4", "koniec")])
def _():
    p = Project(START, STD)
    six = six_day()
    p.add_task("1", 5 * D, [], calendar=six, name="A (6-dniowy) 5d")
    p.add_task("2", 2 * D, [Dep("1", "FS", 0)], name="B (std) 2d, FS+0")
    p.add_task("3", 5 * D, [], calendar=six, name="C (6-dniowy) 5d")
    p.add_task("4", 2 * D, [Dep("3", "FS", D)], name="D (std) 2d, FS+1d")
    return p


@probe("kalendarz_zasobu",
       "G-04/R-RES-02: zadanie BEZ własnego kalendarza z zasobem, który ma kalendarz ze świętem (śr 04.03): zadanie 1 powinno ominąć środę. "
       "Zadanie 2 ma własny kalendarz STANDARD + ten zasób -> przecięcie. Zadanie 3 bez zasobu (kontrola).",
       [("1", "koniec"), ("2", "koniec"), ("3", "koniec")])
def _():
    p = Project(START, STD)
    res_cal = std_with([utc(2026, 3, 4)], "Zasób: święto śr 04.03")
    p.add_resource("1", name="Anna", standard_rate=100.0, calendar=res_cal)
    p.add_task("1", 3 * D, [], name="Bez kalendarza, z zasobem")
    p.assign("1", "1")
    p.add_task("2", 3 * D, [], calendar=STD, name="Własny kalendarz + zasób")
    p.assign("2", "1")
    p.add_task("3", 3 * D, [], name="Kontrola bez zasobu")
    return p


def _holiday_probe(k):
    hol = [utc(2026, 3, 11), utc(2026, 3, 18), utc(2026, 3, 25)][:k]
    p = Project(START, std_with(hol, f"{k} świąt"))
    p.add_task("1", 0, [], name=f"Podsumowanie ({k} świąt)")
    p.add_task("2", 300 * H, [], parent="1", name="Zadanie 300h (7,5 tyg.)")
    return p


for _k in range(4):
    probe(f"swieta_w_dlugim_zadaniu_{_k}",
          f"Rozbieżność M (44 d vs 43 d): zadanie 300 h w podsumowaniu z {_k} świętami (środy 11, 18, 25.03). "
          f"Odczytaj w ProjectLibre CZAS TRWANIA PROJEKTU (Project Information -> Statistics, jak 'Scheduled ... days' w zlotaM.csv) i koniec. "
          f"Hipoteza: exceptionDurationDifference liczy tylko część świąt przy przeskakiwaniu pełnych tygodni, więc oryginał pokaże więcej dni niż silnik.",
          [("*", "projekt_dni"), ("1", "czas_trwania_dni"), ("1", "koniec"), ("2", "koniec")])(lambda k=_k: _holiday_probe(k))


@probe("lag_elapsed_i_ujemny",
       "Lag ELAPSED (zegarowy, 1 dzień = 24 h) i ujemny (zakładka -1d). Czy B startuje po 24 h kalendarzowych, a C przed końcem A?",
       [("2", "start"), ("3", "start"), ("3", "koniec")])
def _():
    p = Project(START, STD)
    p.add_task("1", 2 * D, [], name="A 2d")
    p.add_task("2", D, [Dep("1", "FS", 24 * H, True)], name="B FS+1 edzień")
    p.add_task("3", D, [Dep("1", "FS", -D)], name="C FS-1d (zakładka)")
    return p


@probe("koszty_zasoby",
       "Koszty: praca vs materiał, koszt użycia, koszt stały, jednostki 50%/300%. Porównaj kolumny praca_h i koszt.",
       [("1", "koszt"), ("2", "koszt"), ("3", "koszt"), ("4", "koszt"), ("1", "praca_h"), ("2", "praca_h")])
def _():
    p = Project(START, STD)
    p.add_resource("1", name="Programista", standard_rate=100.0, cost_per_use=50.0)
    p.add_resource("2", name="Cegła (materiał)", standard_rate=20.0, cost_per_use=5.0, kind="material")
    p.add_task("1", D, [], name="8h, Programista 100%")
    p.assign("1", "1", 1.0)
    p.add_task("2", D, [], name="8h, materiał x3")
    p.assign("2", "2", 3.0)
    p.add_task("3", 2 * D, [], fixed_cost=500.0, name="16h, koszt stały 500, Programista 50%")
    p.assign("3", "1", 0.5)
    p.add_task("4", D, [], name="8h, Programista + materiał")
    p.assign("4", "1", 1.0)
    p.assign("4", "2", 2.0)
    return p


@probe("kalendarz_24h",
       "G-20: kalendarz 24 h (00:00-24:00, zapis 00:00-00:00). Zadanie 30 h w kalendarzu 24 h i następne 12 h po nim.",
       [("1", "start"), ("1", "koniec"), ("2", "start"), ("2", "koniec")])
def _():
    p = Project(START, STD)
    c24 = Calendar.twenty_four_hours()
    p.add_task("1", 30 * H, [], calendar=c24, name="30h w kalendarzu 24h")
    p.add_task("2", 12 * H, [Dep("1", "FS", 0)], calendar=c24, name="12h po nim")
    return p


@probe("podsumowanie_powiazanie_w_srodku",
       "Zależność wchodząca i wychodząca ze ŚRODKA podsumowania: S{c1,c2}, T zależy od c1, c2 zależy od T. Kolejność przeliczania i daty rodzica.",
       [("1", "start"), ("1", "koniec"), ("3", "start"), ("4", "start"), ("4", "koniec")])
def _():
    p = Project(START, STD)
    p.add_task("1", 0, [], name="S")
    p.add_task("2", 2 * D, [], parent="1", name="c1 2d")
    p.add_task("3", D, [Dep("4", "FS", 0)], parent="1", name="c2 1d (po T)")
    p.add_task("4", 3 * D, [Dep("2", "FS", 0)], name="T 3d (po c1, poza S)")
    return p


# --------------------------------------------------------------------------- zapis
def build(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    index = []
    for n, (name, question, watch, fn) in enumerate(PROBES, 1):
        p = fn()
        uids = [t.uid for t in _ordered(p)]
        assert uids == [str(i) for i in range(1, len(uids) + 1)], f"{name}: UID muszą być 1..n w kolejności drzewa, są {uids}"
        p.calculate()
        base = f"{n:02d}_{name}"
        with open(os.path.join(out_dir, base + ".xml"), "w", encoding="utf-8") as f:
            f.write(to_mspdi(p, name=name))
        with open(os.path.join(out_dir, base + ".predicted.csv"), "w", encoding="utf-8", newline="") as f:
            f.write(reference_csv(p))
        lines = []
        for uid, what in watch:
            if uid == "*":                                            # wartość całego projektu
                first = min(t.es for t in p.tasks.values() if t.es)
                lines.append(f"CAŁY PROJEKT: czas trwania [dni] = {p.calendar.compare(p.end, first) / (8 * H):g} (jak liczy compare_reference.py)")
                continue
            t = p.tasks[uid]
            val = {"start": fmt(t.es), "koniec": fmt(t.ef), "krytyczne": "TAK" if t.critical else "NIE",
                   "czas_trwania_dni": f"{(t.ef and p.calendar.compare(t.ef, t.es) / (8 * H)):g}",
                   "koszt": f"{t.cost:g}", "praca_h": f"{t.work / H:g}"}[what]
            lines.append(f"zadanie {uid} ({t.name}): {what} = {val}")
        index.append((base, question, lines))
    with open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write(README_HEAD)
        for base, question, lines in index:
            f.write(f"\n### {base}\n\n{question}\n\nSilnik przewiduje:\n\n" + "\n".join(f"- {l}" for l in lines) + "\n")
    return len(index)


README_HEAD = """# Sondy do prawdziwego ProjectLibre

Złote dane S/M/L nie obejmują części reguł (SF, MSO/MFO/SNLT/FNLT/FNET, ALAP, kalendarze zasobów, lagi elapsed, SS gdy poprzednik
dłuższy od następnika, święta w długich zadaniach...). Każdy plik `NN_nazwa.xml` to mały projekt z JEDNYM pytaniem.
Silnik zapisał swoje przewidywanie w `NN_nazwa.predicted.csv`. Tylko prawdziwy ProjectLibre rozstrzygnie, kto ma rację.

## Jak użyć

1. Otwórz `NN_nazwa.xml` w ProjectLibre 1.9.8 (import MSPDI/XML).
   Maszyna z ProjectLibre powinna działać w strefie UTC (tak powstały dane złote; inaczej święta są ignorowane, G-02).
2. Wyeksportuj wynik DOKŁADNIE tym samym sposobem, którym powstały `S_wyniki_referencyjne.csv` / `M_wyniki_referencyjne.csv`
   (te same kolumny: id;wbs;nazwa;...;start;koniec;krytyczne;...) i zapisz obok jako `NN_nazwa.csv`.
3. Porównaj:

       python3 scripts/compare_reference.py probes/NN_nazwa.xml probes/NN_nazwa.csv

   albo wszystkie sondy, które mają już wynik:

       python3 scripts/compare_probes.py probes

4. Rozbieżność NIE oznacza automatycznie błędu w silniku ani w ProjectLibre: to dokładnie ta informacja, której brakowało.
   Wynik wpisz do `docs/comparison-report.md` i do STATUS.md (reguła potwierdzona / odrzucona).

Czego sondy NIE obejmują: kalendarze pochodne (BaseCalendarUID) i G-13 (writer zapisuje tylko kalendarze bazowe),
nadgodziny, kontury pracy, procent ukończenia.

## Sondy
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", default="probes")
    a = ap.parse_args()
    print(f"zapisano {build(a.out)} sond do {a.out}/")


if __name__ == "__main__":
    main()

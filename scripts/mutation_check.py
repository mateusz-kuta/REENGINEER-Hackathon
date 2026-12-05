#!/usr/bin/env python3
"""
Test mutacyjny: sprawdza, czy testy WYKRYWAJĄ błędy. Kopiuje pakiet do katalogu tymczasowego, wstrzykuje jeden celowy błąd
naraz (np. odwrócone useSooner) i uruchamia testy. Mutacja "zabita" = testy zgłosiły porażkę (dobrze).
Mutacja, która "przeżyła" = testy nic nie zauważyły (luka w testach albo błąd równoważny).

    python3 scripts/mutation_check.py            # wszystkie
    python3 scripts/mutation_check.py -k critical
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (nazwa, plik, stary tekst, nowy tekst) - stary tekst musi wystąpić dokładnie raz
MUTATIONS = [
    ("add: useSooner odwrócone (w przód)", "plengine/workcalendar.py",
     "if rem == 0 and use_sooner:", "if rem == 0 and not use_sooner:"),
    ("add: useSooner odwrócone (wstecz)", "plengine/workcalendar.py",
     "if rem == 0 and not use_sooner:", "if rem == 0 and use_sooner:"),
    ("krytyczne: >= zamienione na >", "plengine/scheduler.py",
     "t.critical = t.ef >= t.lf", "t.critical = t.ef > t.lf"),
    ("początek z powiązań: max -> min", "plengine/scheduler.py",
     "begin = max(_dep_forward(p, t, d) for d in t.preds)", "begin = min(_dep_forward(p, t, d) for d in t.preds)"),
    ("LF z następników: min -> max", "plengine/scheduler.py",
     "lf: Optional[int] = min(cands)", "lf: Optional[int] = max(cands)"),
    ("wstecz: use_sooner następnika odwrócone", "plengine/scheduler.py",
     "use = s.has_duration ", "use = not s.has_duration "),
    ("LF rodzica: max -> min", "plengine/scheduler.py",
     "t.lf = max(k.lf for k in kids)", "t.lf = min(k.lf for k in kids)"),
    ("SS/SF wstecz: useSooner False", "plengine/scheduler.py",
     "return cal.add(shifted, t.duration, True)", "return cal.add(shifted, t.duration, False)"),
    ("start projektu pomijany", "plengine/scheduler.py",
     "begin = p.start                            # powiązanie", "begin = 0                            # powiązanie"),
    ("podłoga rodzica: useSooner odwrócone", "plengine/scheduler.py",
     "begin = cal.add(par.floor, 0, not t.has_duration)", "begin = cal.add(par.floor, 0, t.has_duration)"),
    ("wolny zapas: błędna data odniesienia", "plengine/scheduler.py",
     "gap = pcal.compare(pcal.add_back(s.es, d.lag, True), t.ef)", "gap = pcal.compare(pcal.add_back(s.es, d.lag, True), t.es)"),
    ("koszt użycia pomijany", "plengine/costs.py",
     "cost += r.cost_per_use * a.units", "cost += 0"),
    ("materiał liczony do pracy", "plengine/costs.py",
     'a.resource is None or a.resource.kind != "material"', "True"),
    ("materiał mnożony przez czas", "plengine/costs.py",
     "cost += r.standard_rate * a.units            # materiał", "cost += r.standard_rate * a.units * (t.duration / H)  # materiał"),
    ("praca zadania bez zasobów = 0", "plengine/costs.py",
     "return t.duration\n    # zasób", "return 0\n    # zasób"),
    ("koszt stały pomijany", "plengine/costs.py",
     "    cost = t.fixed_cost\n    if t.is_summary:", "    cost = 0.0\n    if t.is_summary:"),
    ("compare: znak odwrócony", "plengine/workcalendar.py",
     "return -self.compare(earlier, later)", "return self.compare(earlier, later)"),
    ("data 0 nie jest 'brak daty' w add", "plengine/workcalendar.py",
     "        if date == 0:\n            return 0\n        if dur >= 0:\n            return self._add_forward", "        if dur >= 0:\n            return self._add_forward"),
]


def run_tests(pkg_dir):
    env = dict(os.environ, PYTHONPATH=pkg_dir)
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                       cwd=pkg_dir, env=env, capture_output=True, text=True, timeout=600)
    return r.returncode, r.stderr[-400:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-k", help="tylko mutacje, których nazwa zawiera ten tekst")
    a = ap.parse_args()
    killed, survived, broken = [], [], []
    for name, rel, old, new in MUTATIONS:
        if a.k and a.k not in name:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            dst = os.path.join(tmp, "pkg")
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("__pycache__", ".git", "*.zip"))
            path = os.path.join(dst, rel)
            text = open(path, encoding="utf-8").read()
            if text.count(old) != 1:
                broken.append((name, f"wzorzec występuje {text.count(old)}x (musi być 1x)"))
                continue
            open(path, "w", encoding="utf-8").write(text.replace(old, new))
            code, tail = run_tests(dst)
            (killed if code != 0 else survived).append(name)
            print(f"  {'ZABITA  ' if code != 0 else 'PRZEŻYŁA '} {name}", flush=True)
    total = len(killed) + len(survived)
    print(f"\nzabite: {len(killed)}/{total}")
    for n in survived:
        print(f"  PRZEŻYŁA (luka w testach albo błąd równoważny): {n}")
    for n, why in broken:
        print(f"  NIE ZASTOSOWANO: {n} - {why}")
    return 1 if survived or broken else 0


if __name__ == "__main__":
    raise SystemExit(main())

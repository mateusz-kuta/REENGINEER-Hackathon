#!/usr/bin/env python3
"""Porównuje wszystkie sondy z probes/, które mają wynik z ProjectLibre (NN_nazwa.csv obok NN_nazwa.xml)."""
import glob
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
d = sys.argv[1] if len(sys.argv) > 1 else "probes"
done = missing = 0
for xml in sorted(glob.glob(os.path.join(d, "*.xml"))):
    ref = xml[:-4] + ".csv"
    if not os.path.exists(ref):
        missing += 1
        continue
    done += 1
    print(f"=== {os.path.basename(xml)}")
    subprocess.run([sys.executable, os.path.join(here, "compare_reference.py"), xml, ref])
print(f"\nporównano: {done}, bez wyniku z ProjectLibre: {missing}")

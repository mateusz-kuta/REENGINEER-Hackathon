import csv
import sys
from pathlib import Path


def load_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(2048)
        f.seek(0)
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.DictReader(f, delimiter=delimiter)
        return [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in reader]


def main() -> None:
    if len(sys.argv) != 3:
        print("Usage: python diff_csv.py <expected.csv> <actual.csv>")
        sys.exit(1)

    exp_rows = load_rows(Path(sys.argv[1]))
    act_rows = load_rows(Path(sys.argv[2]))

    print(f"Expected rows: {len(exp_rows)} | Actual rows: {len(act_rows)}")
    diffs = 0
    for idx, exp in enumerate(exp_rows):
        if idx >= len(act_rows):
            print(f"[MISSING ROW {idx}] {exp}")
            diffs += 1
            continue
        act = act_rows[idx]
        if exp != act:
            diffs += 1
            changed = {
                k: (exp.get(k), act.get(k))
                for k in set(exp.keys()) | set(act.keys())
                if exp.get(k) != act.get(k)
            }
            print(f"[DIFF ROW {idx}] {changed}")

    if diffs == 0:
        print("OK: 100% zgodności CSV.")
    else:
        print(f"Znaleziono {diffs} rozbieżnych wierszy.")
        sys.exit(2)


if __name__ == "__main__":
    main()

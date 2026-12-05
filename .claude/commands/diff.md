---
description: Zdiagnozuj rozbieżności CSV dla projektu (S, M, L lub K)
argument-hint: <projekt: S | M | L | K>
---
1. Uruchom testy porównawcze dla projektu: $ARGUMENTS (`python golden-tests/scripts/diff_csv.py` na oczekiwanym i aktualnym CSV).
2. Jeśli są rozbieżności, użyj subagenta `diff-investigator` (diagnoza i poprawa docs).
3. Następnie użyj subagenta `spec-implementer`, aby poprawił kod według zaktualizowanych reguł.
4. Uruchom porównanie ponownie, zaktualizuj `docs/STATUS.md` i `docs/comparison-report.md`, zrób commit.

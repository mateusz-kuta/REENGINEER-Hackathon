# RE:LEGACY — ProjectLibre 1.9.8 → TypeScript

## Cel
Odtworzyć silnik harmonogramowania ProjectLibre 1.9.8 w `new-engine/` (TypeScript + web UI: import XML, tabela zadań, wykres Gantta, ścieżka krytyczna, eksport CSV), spisać dokumentację w `docs/` i osiągnąć maksymalną zgodność CSV (projekty S, M, L; M ma koszt 31 080) oraz obsłużyć projekt kontrolny K na żywo.

## Model pracy (clean room)
Trzech subagentów w `.claude/agents/` (każdy ma własny kontekst i NIE widzi tego pliku — ich zasady są w ich plikach):
- `legacy-tracer` — jako jedyny czyta `legacy-java/`; zapisuje reguły do `docs/rules-*.md`.
- `spec-implementer` — koduje `new-engine/` wyłącznie z `docs/` i `golden-tests/`; nie czyta Javy.
- `diff-investigator` — tylko diagnozuje rozbieżności; poprawki kodu zawsze robi `spec-implementer`.

Główna sesja koordynuje: deleguje, czyta krótkie raporty, aktualizuje `docs/STATUS.md`.

## Zasady
1. **Stan w plikach:** na początku sesji przeczytaj `docs/STATUS.md`; po każdym istotnym kroku zaktualizuj go i zrób commit.
2. **Izolacja 200k LOC:** nie ładuj `legacy-java/` hurtowo. Deleguj do `legacy-tracer`, jeden temat na wywołanie (np. „calendars”, „forward pass”).
3. **Ignoruj UI:** w Javie pomijaj Swing/GUI/rysowanie Gantta, chyba że wywołują przeliczanie harmonogramu lub kosztów.
4. **Kod `new-engine/`:** przed regułą wypisz 2–5 linii założeń. Kod prosty i deterministyczny; `src/engine/` (obliczenia), `src/io/` (XML/CSV), `src/ui/` (widok) rozdzielone; bez zbędnych abstrakcji i bez przepisywania Javy 1:1.
5. **Dane referencyjne są niezmienne:** nigdy nie edytuj `golden-tests/expected-csv/` ani `golden-tests/inputs/`. Gdy test nie przechodzi, błąd jest w kodzie lub w regule, nie w danych.
6. **Format reguły** w `docs/rules-*.md`: ścieżka Javy + metoda, wzór lub krótki cytat, poziom pewności (pewna / prawdopodobna / niepewna).
7. **Pułapki oryginału:** minimum 5, po jednej linii w `docs/gotchas-projectlibre.md`, z lokalizacją w kodzie.
8. **Dziennik błędów AI:** gdy test różnicowy obali regułę zapisaną przez AI, od razu dopisz wpis do `docs/ai-failures-log.md`.
9. **Kontekst:** domyślnie Sonnet; trzymaj zwięzły kontekst. Czynności człowieka (`/clear`, zmiana konta) są opisane w sekcji „Przekazanie” w `docs/STATUS.md`.

## Komendy
- Testy: `cd new-engine && npm test`
- Porównanie CSV: `python golden-tests/scripts/diff_csv.py <expected.csv> <actual.csv>`
- `/trace <temat>` — zlecenie badania Javy; `/diff <projekt>` — diagnoza rozbieżności dla S, M, L lub K

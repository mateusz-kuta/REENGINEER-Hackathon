# RE:LEGACY — ProjectLibre 1.9.8 Reverse Engineering & Modernization

## Cel
Odtworzyć działanie silnika harmonogramowania ProjectLibre 1.9.8 w `new-engine/` (TypeScript + web UI z importem XML, tabelą zadań, wykresem Gantta, podświetleniem ścieżki krytycznej i eksportem CSV), spisać dokumentację techniczną w `docs/` oraz osiągnąć maksymalną zgodność CSV (projekty S, M, L) i obsłużyć projekt kontrolny K na żywo.

## Zasady pracy
1. **Stan w plikach:** Na początku każdej sesji przeczytaj `docs/STATUS.md`. Po każdym istotnym kroku lub zmianie konta zaktualizuj `docs/STATUS.md` i wykonaj commit w Git.
2. **Izolacja 200k LOC:** Nie ładuj hurtowo `legacy-java/`. Analizę kodu Javy zlecaj subagentom `legacy-tracer` i `diff-investigator`, zapisując wnioski w `docs/rules-*.md` oraz `docs/gotchas-projectlibre.md`.
3. **Ignoruj UI:** W `legacy-java/` pomijaj klasy Swing / GUI / rysowanie Gantta, chyba że wywołują bezpośrednio przeliczanie harmonogramu lub kosztów.
4. **Karpathy + Ponytail dla `new-engine/`:**
   - Wypisz krótko założenia przed implementacją reguły.
   - Pisz prosty, deterministyczny kod oddzielający silnik (`src/engine/`) od I/O (`src/io/`) i widoku (`src/ui/`).
   - Zero nadmiarowych abstrakcji i zero przepisywania Javy 1:1.
5. **Modele i limity:** Domyślnie używaj Sonneta. Trzymaj zwięzły kontekst, używaj `/clear` po zakończonym wątku i przełączaj konta (`claude1` -> `claude2` -> `claude3` -> `claude4`) przez `docs/STATUS.md`.
6. **Pułapki oryginału (max 5 pkt):** Każde nietypowe zachowanie lub błąd ProjectLibre (np. strefy czasowe, święta vs zasoby, „Unassigned”, data startu projektu) zapisuj od razu w `docs/gotchas-projectlibre.md` z lokalizacją w kodzie.

## Komendy
- Testy: `cd new-engine && npm test`
- Porównanie CSV: `python golden-tests/scripts/diff_csv.py <expected.csv> <actual.csv>`

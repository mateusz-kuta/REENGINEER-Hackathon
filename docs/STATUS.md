# STATUS PROJEKTU

**Aktualny etap:** [0: Setup & Golden Tests | 1: Reverse Engineering | 2: Silnik & CSV | 3: Web UI & Demo | 4: Dopięcie & Dokumentacja]
**Aktywne konto:** `claude1`

## Ukończone
- [ ] Uruchomiono ProjectLibre 1.9.8 i przygotowano testy referencyjne (w tym projekt M z kosztem 31 080)
- [ ] Zmapowano architekturę i model danych (`docs/architecture.md`, `docs/data-model.md`)
- [ ] Spisano reguły: kalendarze, zależności, ograniczenia, CPM/summary, koszty/zasoby
- [ ] Zebrano min. 5 pułapek ProjectLibre (`docs/gotchas-projectlibre.md`)
- [ ] Działa silnik w TypeScriptcie + import XML + eksport CSV
- [ ] Działa UI na żywo: tabela, Gantta, podświetlenie ścieżki krytycznej, eksport CSV
- [ ] Zweryfikowano zgodność CSV (S, M, L) oraz test otwarcia nieznanego projektu K

## Rozbieżności / zadania do wyjaśnienia
1. *(wpisz konkretne różnice)*

## Następny krok dla kolejnego konta
1. Uruchomić `legacy-tracer` do zmapowania klas domenowych w `legacy-java/` i uzupełnienia `docs/architecture.md` oraz `docs/data-model.md`.
2. Przygotować eksport CSV i zbiory testowe w `golden-tests/`.

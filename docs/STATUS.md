# STATUS PROJEKTU

**Etap:** 0 — Setup & Golden Tests
<!-- dozwolone wartości: 0 Setup & Golden Tests | 1 Reverse Engineering | 2 Silnik & CSV | 3 Web UI & Demo | 4 Dopięcie & Dokumentacja -->
**Aktywne konto:** claude1

## Ukończone
- [ ] Uruchomiono ProjectLibre 1.9.8 i przygotowano testy referencyjne (w tym projekt M z kosztem 31 080)
- [ ] Zmapowano architekturę i model danych (`docs/architecture.md`, `docs/data-model.md`)
- [ ] Spisano reguły: kalendarze, zależności, ograniczenia, CPM/summary, koszty/zasoby
- [ ] Zebrano min. 5 pułapek ProjectLibre (`docs/gotchas-projectlibre.md`)
- [ ] Działa silnik w TypeScripcie + import XML + eksport CSV
- [ ] Działa UI na żywo: tabela, Gantt, ścieżka krytyczna, eksport CSV
- [ ] Zweryfikowano zgodność CSV (S, M, L) oraz test nieznanego projektu K

## Decyzje (i dlaczego)
<!-- np. "Daty jako UTC ISO — bo strefy czasowe to pułapka oryginału" -->
-

## Nie powtarzaj
<!-- rzeczy już zbadane lub odrzucone, żeby kolejne konto nie zaczynało od zera -->
-

## Rozbieżności / zadania do wyjaśnienia
<!-- format: projekt | uid zadania | pole | oczekiwane vs aktualne | status (nowa / zdiagnozowana / do poprawy w kodzie / zamknięta) -->
1.

## Następny krok
1. `/trace calendars`, potem dependencies, constraints, cpm, costs (jeden temat na wywołanie).
2. Przygotować eksport CSV i zbiory testowe w `golden-tests/` (robi człowiek; deny w settings.json blokuje agentów).

## Przekazanie (czynności człowieka, nie agenta)
- Zrób commit stanu przed `/clear` lub zmianą konta.
- Zmień „Aktywne konto” powyżej i uruchom nową sesję: pierwsza komenda to przeczytanie tego pliku.
- Subagenci aktualizujący ten plik uruchamiaj po kolei, nie równolegle (konflikty edycji).

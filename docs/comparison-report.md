# Raport zgodności wyników z ProjectLibre 1.9.8

Źródło prawdy: `golden-tests/` (pewne, z prawdziwego ProjectLibre). Silnik: `plengine` 0.1.0.
Odtworzenie: `python3 scripts/compare_reference.py golden-tests/M_migracja_magazynu.xml golden-tests/M_wyniki_referencyjne.csv --zlota golden-tests/zlotaM.csv`
oraz `python3 -m unittest tests.test_golden`.

## Podsumowanie wyników (CSV)
| Zbiór testowy | Liczba zadań | Zgodność `start` | Zgodność `finish` | Zgodność `critical` | Koszt całkowity | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Projekt S | 8 | 8/8 | 8/8 | 8/8 | 0 (zgodny), praca 240 h | zgodny |
| Projekt M | 15 | 15/15 | 15/15 | 15/15 | **31 080 (zgodny)**, praca 528 h | zgodny, 1 rozbieżność (poziom projektu) |
| Projekt L | 145 | brak referencji per zadanie | brak | brak | 0 (zgodny), praca 7 937,6 h | podsumowanie zgodne |

Dodatkowo zgodne w S i M: czas trwania zadań i rodziców, praca i koszt per zadanie, flaga sumaryczne i kamień milowy,
ścieżka krytyczna z JSON. W L zgodne: start 2000-01-03 08:00, koniec 2001-04-26 17:00, czas trwania 344 d,
praca 7 937,6 h, koszt 0.

## Analiza rozbieżności
| Projekt | Obiekt | Pole | Oczekiwane vs aktualne | Status |
|---|---|---|---|---|
| M | cały projekt | czas trwania ("Scheduled" w `zlotaM.csv`) | 44 d vs 43 d | nowa |

**Opis.** Wszystkie czasy trwania zadań i rodziców w M zgadzają się (np. Faza 2 = 24 d, z majówką w środku), a różni się tylko
czas trwania całego projektu. M jest jedynym z trzech projektów, który ma święta w swoim zakresie (6 IV i 1 V). S i L nie mają
żadnego, i tam czas trwania zgadza się co do dnia (20 d i 344 d).
Hipoteza do sprawdzenia `/trace`: `CalendarDefinition.compare` przeskakuje pełne tygodnie i poprawkę za wyjątki liczy w
`exceptionDurationDifference` (`CalendarDefinition.java:484–498`). Przy co najmniej dwóch świętach w przeskakiwanym zakresie
zlicza prawdopodobnie tylko jedno. Faza 2 ma w zakresie jedno święto i wychodzi poprawnie. Test:
`tests/test_golden.py::test_M_project_duration_OPEN_DISCREPANCY` (oznaczony jako oczekiwany błąd).

## Co ustalono dzięki danym referencyjnym
- **G-02 (strefa a święta):** golden CSV powstał przy zachowaniu odpowiadającym strefie UTC. Z `--jvm-offset 1` 10 pól M przestaje się zgadzać
  (święta ignorowane), z 0 zgadza się wszystko. Domyślne `--jvm-offset 0` jest więc właściwe dla tych danych.
- **G-01 (13:00 po 4 h)**, **G-05 (Unassigned liczy się do pracy: 240 h w S, 528 h w M)**, **R-DEP-04** (kamień milowy po FS zostaje
  w tym samym dniu 17:00), **R-DEP-06** (lag w dniach), SS i FF z lagiem w przebiegu wprzód i wstecz, SNET, rodzice (daty, czas trwania,
  krytyczność), święto w środku zadania (majówka w M), koszt przypisań (stawki z `StandardRate`, jednostki 50% i 100%).

## Czego te dane NIE pokrywają (nadal niezweryfikowane)
SF, ograniczenia MSO/MFO/SNLT/FNLT/FNET i ALAP, SNET w dniu wolnym (G-17), lag ciągły i procentowy, kalendarze zasobów i pochodne
(G-04, G-13), przecięcie kalendarzy, koszt użycia i zasoby materiałowe, wiele świąt w jednym przeskoku tygodni (zob. wyżej),
wyniki per zadanie dla L (flagi krytyczne, rodzice). Projekt K (nieznany) może to wszystko ujawnić.

## Dodatek: co wykryły testy losowe (po złotych danych)
Losowe projekty (150 ziaren, kalendarze ze świętami, hierarchia, zasoby, wszystkie typy zależności) wskazały układy, w których silnik robi coś
nieoczywistego, a **złote S/M/L ich nie zawierają**, więc nie wiadomo, czy ProjectLibre robi tak samo:

| Układ | Silnik | Dowód | Sonda |
|---|---|---|---|
| A(5d) -SS-> B(1d), A kończy projekt | A: zapas +32 h, nic krytycznego | `OpenQuestions` w `test_properties.py` | `02_`, `03_` |
| A(6-dniowy) -FS-> B(standardowy), lag 0 | start B w sobotę 08:00 | `OpenQuestions` | `10_` |
| kalendarze o różnych wzorcach dnia | zapas całkowity od −0,5 h do −9 h | `OpenQuestions` | `10_` |
| FF z dłuższym następnikiem | start przed startem projektu | zgodne z R-CON-04 kr. 1 | `04_` |
| `add(sobota 10:00, 0, true)` | poniedziałek 17:00 | `test_oracle.py` (charakteryzacja) | `09_` |

Przy jednym kalendarzu projektu własności zapasu, krytyczności i zależności (wszystkie 4 typy) zachodzą na 2100 losowych zadaniach bez wyjątku.

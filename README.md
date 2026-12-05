# plengine: silnik harmonogramu jak ProjectLibre 1.9.8

Czysty Python (sama biblioteka standardowa, Python ≥ 3.9). Odtwarza reguły z `docs/rules-*.md`
projektu RE:LEGACY: importuje MSPDI (XML), liczy harmonogram trzema przebiegami CPM i eksportuje CSV.

> **Status: zweryfikowany na danych referencyjnych z prawdziwego ProjectLibre 1.9.8** (`golden-tests/`):
> projekty S (8 zadań) i M (15 zadań, koszt 31 080) zgadzają się w 100% we wszystkich polach, a podsumowanie
> projektu L (145 zadań, 32 zasoby) zgadza się co do dnia, godziny i pracy. **Jedna znana rozbieżność:** czas trwania
> całego projektu M (44 d oczekiwane vs 43 d), zob. `docs/comparison-report.md`. Reguły, których dane referencyjne nie
> dotykają (SF, MSO/MFO/SNLT/FNLT/FNET/ALAP, kalendarze zasobów, materiały), pozostają niezweryfikowane.

## Szybki start

```bash
python3 -m unittest discover -s tests -t .          # 53 testy (w tym zgodność z golden-tests)
python3 -m plengine examples/sample.xml --summary    # CSV na stdout, podsumowanie na stderr
python3 -m plengine golden-tests/M_migracja_magazynu.xml --format reference -o M_out.csv   # format jak *_wyniki_referencyjne.csv
python3 scripts/compare_reference.py golden-tests/M_migracja_magazynu.xml \
    golden-tests/M_wyniki_referencyjne.csv --zlota golden-tests/zlotaM.csv   # porównanie z referencją
python3 -m plengine projekt.xml -o wynik.csv --jvm-offset 1
```

Jako biblioteka:

```python
from plengine import Calendar, Project, WORK_DAY as D, fmt, utc, load_mspdi, to_csv

p = Project(start=utc(2026, 3, 2, 8), calendar=Calendar.standard([utc(2026, 3, 3)]))  # wtorek wolny
p.add_task("A", 2 * D)
p.add_task("B", 3 * D, [("A", "FS")])            # (poprzednik, typ, lag_ms)
p.calculate()
print(fmt(p.tasks["B"].es), fmt(p.tasks["B"].ef))

p = load_mspdi("projekt.xml"); p.calculate(); print(to_csv(p))
```

## Układ

| Plik | Zawartość | Reguły |
|---|---|---|
| `plengine/workcalendar.py` | `Calendar`: `add`, `add_back`, `compare`, `adjust_inside`, `intersect` | R-CAL-01..12 |
| `plengine/project.py` | model: `Task`, `Dep`, `Resource`, `Assignment`, `Project`, okna ograniczeń | R-CON-01, R-RES-01 |
| `plengine/scheduler.py` | kolejność, 3 przebiegi, rodzice, zapas, krytyczność | R-CPM-*, R-DEP-*, R-CON-04/05 |
| `plengine/costs.py` | praca (w tym Unassigned) i koszt | R-RES-05..09 |
| `plengine/mspdi.py` | import XML | R-IMP-01..13 |
| `plengine/export.py` | CSV: ogólny (`to_csv`) i referencyjny (`reference_csv`) | format znany z S i M |
| `plengine/mspdi_writer.py` | `to_mspdi`: zapis projektu do XML (testy okrężne, sondy) | |
| `plengine/cli.py` | `python -m plengine` | |
| `scripts/make_probes.py` | generuje `probes/`: małe projekty XML z jednym pytaniem każdy + przewidywania silnika | |
| `scripts/compare_probes.py` | porównuje sondy z wynikami z prawdziwego ProjectLibre | |
| `scripts/mutation_check.py` | test mutacyjny: czy testy wykrywają celowo wstrzyknięte błędy | |
| `scripts/compare_reference.py` | porównanie z wynikami referencyjnymi | |
| `golden-tests/` | XML-e i wyniki z prawdziwego ProjectLibre (S, M, L) | |
| `docs/comparison-report.md` | raport zgodności | |

Daty to `int` ms UTC, 0 = „brak daty”. Czas trwania to ms **czasu roboczego**; „1 dzień” = 8 h zawsze.

## Co jest zaimplementowane

- Kalendarz: tydzień + wyjątki, `add`/`compare`/`add_back` (asymetria 13:00 vs 12:00, `useSooner`), przecięcie kalendarzy.
- Powiązania FS/SS/FF/SF, lag dodatni, ujemny (lead) i ciągły (`ed`), kamienie milowe i rodzice jako następniki.
- Ograniczenia ASAP, ALAP (trzeci przebieg), MSO, MFO, SNET, SNLT, FNET, FNLT, `honorRequiredDates`.
- Zadania nadrzędne: daty z dzieci, powiązania do/od rodzica, zagnieżdżenie, LF rodzica = max LF dzieci.
- Zapas całkowity i wolny, krytyczność `EF >= LF` na surowych ms.
- Zasoby: wybór kalendarza przypisania (R-RES-02), wiele przypisań (koniec = max), Unassigned, praca, koszt (stawka, koszt użycia, koszt stały, materiały).
- Import MSPDI: kalendarze (stary i nowy styl wyjątków), hierarchia z OutlineLevel, powiązania z lagiem, ograniczenia, zasoby, przypisania.

## Tryby zgodności (wierne oryginałowi, także błędom)

- `faithful=True` (domyślnie): kalendarz pochodny nie dziedziczy świąt z bazy (G-13), więc zadanie z zasobem „przechodzi” przez święto (G-04). `--no-quirks` wyłącza to zachowanie.
- `--jvm-offset H`: strefa maszyny, na której powstał golden CSV (G-02). Przy H ≠ 0 święta w kalendarzach są ignorowane, jak w opisie R-IMP-02a. **Dane M rozstrzygają: golden pasuje do H = 0** (domyślne).
- `--no-honor-required`: wyłącza `honorRequiredDates` (domyślnie włączone, jak w oryginale).

## Jak jest testowane

    python3 -m unittest discover -s tests -t .        # ok. 6 s
    python3 scripts/mutation_check.py                 # ok. 2 min: czy testy łapią wstrzyknięte błędy (18 mutacji)

| Warstwa | Plik | Co pilnuje |
|---|---|---|
| Złote dane | `test_golden.py` | S i M per zadanie, L w sumie, CSV bajt w bajt, wrażliwość na strefę czasową |
| Wzorzec kalendarza | `test_oracle.py` | `add`, `add_back`, `compare`, przecięcie na 40 losowych kalendarzach, porównane z niezależnym liczeniem przez nakładanie przedziałów |
| Własności | `test_properties.py` | 150 losowych projektów: determinizm, niezależność od kolejności, zależności spełnione, zapas, wolny zapas (wzór R-DEP-12 liczony osobno), koszty (wzór liczony osobno), testy metamorficzne |
| Okrężne | `test_roundtrip.py` | projekt → XML → import → te same daty, zapasy, koszty (hierarchia, zasoby, kalendarze, wszystkie ograniczenia) |
| Granice dnia | `test_boundaries.py` | surowe ms na końcu dnia dla SS/SF, których nie widzą złote CSV |
| CLI | `test_cli.py` | zły plik, katalog, nie-XML, nie-MSPDI: komunikat po polsku i kod 2, nigdy `Traceback` |
| Sondy | `test_probes.py` | XML dla ProjectLibre po wczytaniu daje dokładnie przewidywanie |

Testy `*_UNVERIFIED` i `*_CHARACTERIZATION` (`test_properties.OpenQuestions`, `test_oracle`) **utrwalają to, co silnik robi dziś**,
nie to, co robi ProjectLibre. Gdy przyjdą wyniki sond, trzeba je zastąpić prawdziwymi oczekiwaniami.

**Co wykryło testowanie (poza błędami samych testów):**
- CLI pokazywało `Traceback` dla katalogu zamiast pliku, a XML spoza MSPDI kończył się kodem 0 i pustym wynikiem. Naprawione.
- `arrange()` źle porządkował zależność wchodzącą/wychodzącą ze środka podsumowania. Naprawione (sort topologiczny po węzłach B/E).
- Test mutacyjny pokazał dwie luki: surowe LF dla SS/SF na granicy dnia i wzór wolnego zapasu (złote CSV nie mają tych kolumn). Dodane testy.
- Cztery zachowania, których dane złote nie rozstrzygają (niżej): to NIE są potwierdzone błędy, tylko pytania do sond.

## Czego NIE ma lub co jest niepewne

**Otwarta rozbieżność:** czas trwania projektu M (44 d vs 43 d). Hipoteza (nieprzetestowana, wymaga kodu oryginału):
`exceptionDurationDifference` w `compare` zlicza przy skoku o pełne tygodnie tylko jedno z dwóch świąt. Pojedyncze
święto (Faza 2 w M) wychodzi poprawnie. Ryzyko: nieznany projekt K z kilkoma świętami.

**Zweryfikowane danymi (S, M, L):** G-01, G-05, R-DEP-04/06, SS i FF z lagiem wprzód i wstecz, SNET, rodzice, kamienie milowe,
krytyczność, święta bazowego kalendarza (stary styl `DayType 0`), koszt przypisań i stawki (`StandardRate`), praca z Unassigned.

**Pytania wykryte przez losowe testy (sondy w `probes/`):**
- **SS/SF, poprzednik dłuższy od następnika** (`02_`, `03_`): A(5d) -SS-> B(1d) daje A zapas +32 h i NIC krytycznego (LF = tydzień po końcu projektu),
  bo LF z SS = LS następnika + czas trwania poprzednika i tylko brak następników sięga po koniec projektu. W losowych projektach z SS/SF 8–21% (zależnie od mieszanki typów i hierarchii) nie ma zadania krytycznego.
  Z samymi FS/FF: 0 wyjątków na 600 projektów. Złote S/M/L nie mają zadania, którego wszystkie następniki to SS/SF.
- **Kalendarze zadań różne** (`10_`): następnik w kalendarzu standardowym może dostać start w SOBOTĘ (lag w kalendarzu poprzednika, brak dosunięcia do własnego);
  przy kalendarzach o różnych wzorcach dnia pojawia się ujemny zapas (od −0,5 h do −9 h). Z jednym kalendarzem: 0 naruszeń na 2100 zadań, także z SF.
- **FF/SF cofają start PRZED start projektu** (`01_`, `04_`): zgodne z R-CON-04 krok 1, ale bez potwierdzenia danymi.
- **`add(data, 0)` zaczęte w czasie wolnym** (`09_`): z czasu wolnego wewnątrz dnia daje koniec zakresu, z dnia wolnego koniec NASTĘPNEGO dnia roboczego (sobota 10:00 → pon 17:00).

**Nadal niezweryfikowane (brak danych):**
1. SF oraz MSO/MFO/SNLT/FNLT/FNET/ALAP. Ich przebieg wstecz wyprowadzono z zasady „pola early↔late zamienione”, nie z linii kodu.
2. SNET w dniu wolnym (G-17), lag ciągły i procentowy (procentowy nieobsługiwany, import ostrzega).
3. Kalendarze zasobów i pochodne (G-04, G-13), przecięcie kalendarzy, koszt użycia, zasoby materiałowe, nadgodziny, kontury pracy.
4. Trzeci przebieg ALAP (R-CON-05 „prawdopodobna”): przyjęto, że nadpisuje daty bieżące wszystkich zadań.
5. L: brak wyników per zadanie, więc flagi krytyczne i rodzice L nie są sprawdzone.
6. Format CSV: `--format reference` odtwarza pliki referencyjne S i M **bajt w bajt** (test w `test_golden.py`). Dla ograniczeń innych niż SNET i dla lagu ciągłego format tekstu (`ograniczenie`, `poprzedniki`) jest zgadywany.
7. Poza zakresem: planowanie ręczne, G-16 (`ScheduleFromStart=0`), FNLT/FNET na rodzicach, reguły FixedUnits/Work.

## Następne kroki

1. Rozstrzygnąć rozbieżność M (44 vs 43): `/trace` na `CalendarDefinition.compare` i `exceptionDurationDifference`.
2. Gdy pojawią się nowe pliki referencyjne z innymi ograniczeniami (MSO, FNLT...) lub lagiem ciągłym, sprawdzić zapis w kolumnach `ograniczenie` i `poprzedniki` (`export._constraint_text`, `_lag_text`).
3. Uruchomić sondy z `probes/` (19 małych projektów, instrukcja w `probes/README.md`) w prawdziwym ProjectLibre, wyeksportować CSV tak jak S i M
   i porównać: `python3 scripts/compare_probes.py probes`. Potwierdzone sondy przenieść do `golden-tests/`, a testy `*_UNVERIFIED` zastąpić prawdziwymi.
4. Gdy test obali coś, co uznaliśmy za prawdę, dopisz wpis do `docs/ai-failures-log.md`.

## Dodawanie testów różnicowych

Gdy test obali coś, co uznaliśmy za prawdę, dopisz wpis do `docs/ai-failures-log.md` (3 linie) i dodaj test w `tests/`, który
pilnuje poprawnego zachowania.

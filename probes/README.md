# Sondy do prawdziwego ProjectLibre

Złote dane S/M/L nie obejmują części reguł (SF, MSO/MFO/SNLT/FNLT/FNET, ALAP, kalendarze zasobów, lagi elapsed, SS gdy poprzednik
dłuższy od następnika, święta w długich zadaniach...). Każdy plik `NN_nazwa.xml` to mały projekt z JEDNYM pytaniem.
Silnik zapisał swoje przewidywanie w `NN_nazwa.predicted.csv`. Tylko prawdziwy ProjectLibre rozstrzygnie, kto ma rację.

## Jak użyć

1. Otwórz `NN_nazwa.xml` w ProjectLibre 1.9.8 (import MSPDI/XML).
   Maszyna z ProjectLibre powinna działać w strefie UTC (tak powstały dane złote; inaczej święta są ignorowane, G-02).
2. Wyeksportuj wynik DOKŁADNIE tym samym sposobem, którym powstały `S_wyniki_referencyjne.csv` / `M_wyniki_referencyjne.csv`
   (te same kolumny: id;wbs;nazwa;...;start;koniec;krytyczne;...) i zapisz obok jako `NN_nazwa.csv`.
3. Porównaj:

       python3 scripts/compare_reference.py probes/NN_nazwa.xml probes/NN_nazwa.csv

   albo wszystkie sondy, które mają już wynik:

       python3 scripts/compare_probes.py probes

4. Rozbieżność NIE oznacza automatycznie błędu w silniku ani w ProjectLibre: to dokładnie ta informacja, której brakowało.
   Wynik wpisz do `docs/comparison-report.md` i do STATUS.md (reguła potwierdzona / odrzucona).

Czego sondy NIE obejmują: kalendarze pochodne (BaseCalendarUID) i G-13 (writer zapisuje tylko kalendarze bazowe),
nadgodziny, kontury pracy, procent ukończenia.

## Sondy

### 01_sf_podstawowe

SF (start-do-końca): czy następnik z SF kończy się nie wcześniej niż START poprzednika, i czy to cofa jego start PRZED start projektu? (brak SF w danych złotych)

Silnik przewiduje:

- zadanie 2 (Następnik SF+0): start = Thu 2026-02-26 08:00
- zadanie 2 (Następnik SF+0): koniec = Fri 2026-02-27 17:00
- zadanie 4 (Następnik SF+1d): start = Fri 2026-02-27 08:00
- zadanie 4 (Następnik SF+1d): koniec = Mon 2026-03-02 17:00

### 02_ss_poprzednik_dluzszy

KRYTYCZNOŚĆ przy SS: A(5d) -SS-> B(1d); A wyznacza koniec projektu. Czy A jest krytyczne? Silnik: NIE (LF=tydzień po końcu, zapas 32 h, nic krytycznego). Klasyczne CPM/MS Project: TAK.

Silnik przewiduje:

- zadanie 1 (A 5d): krytyczne = NIE
- zadanie 2 (B 1d, SS z A): krytyczne = NIE
- zadanie 1 (A 5d): start = Mon 2026-03-02 08:00
- zadanie 2 (B 1d, SS z A): start = Mon 2026-03-02 08:00

### 03_ss_z_lagiem_krytycznosc

To samo co wyżej, ale SS+1d (A 5d, B 1d). Czy A jest krytyczne?

Silnik przewiduje:

- zadanie 1 (A 5d): krytyczne = NIE
- zadanie 2 (B 1d, SS+1d z A): krytyczne = NIE
- zadanie 2 (B 1d, SS+1d z A): start = Tue 2026-03-03 08:00

### 04_ff_nastepnik_dluzszy

FF z DŁUŻSZYM następnikiem: E(1d) -FF-> F(5d). Gdzie ProjectLibre stawia START F (silnik: koniec E minus 5 dni = PRZED start projektu)?

Silnik przewiduje:

- zadanie 2 (F 5d, FF z E): start = Tue 2026-02-24 08:00
- zadanie 2 (F 5d, FF z E): koniec = Mon 2026-03-02 17:00
- zadanie 1 (E 1d): krytyczne = TAK
- zadanie 2 (F 5d, FF z E): krytyczne = TAK

### 05_ograniczenia_mso_mfo

MSO i MFO: data PÓŹNIEJSZA od wynikającej z powiązań (B) i WCZEŚNIEJSZA (C, konflikt z powiązaniem). Co wygrywa?

Silnik przewiduje:

- zadanie 2 (B MSO czw 12.03 (później)): start = Thu 2026-03-12 08:00
- zadanie 2 (B MSO czw 12.03 (później)): koniec = Thu 2026-03-12 17:00
- zadanie 3 (C MSO wt 03.03 (wcześniej niż powiązanie)): start = Tue 2026-03-03 08:00
- zadanie 3 (C MSO wt 03.03 (wcześniej niż powiązanie)): koniec = Tue 2026-03-03 17:00
- zadanie 5 (D MFO pt 13.03 17:00 (później)): start = Fri 2026-03-13 08:00
- zadanie 5 (D MFO pt 13.03 17:00 (później)): koniec = Fri 2026-03-13 17:00
- zadanie 6 (E MFO wt 03.03 17:00 (wcześniej)): start = Tue 2026-03-03 08:00
- zadanie 6 (E MFO wt 03.03 17:00 (wcześniej)): koniec = Tue 2026-03-03 17:00

### 06_ograniczenia_snlt_fnlt

SNLT i FNLT ('nie później niż'): data PÓŹNIEJSZA niż powiązanie (powinno nie działać) i WCZEŚNIEJSZA (G-15: cofa zadanie przed poprzednika?).

Silnik przewiduje:

- zadanie 2 (B SNLT pt 13.03 (później)): start = Thu 2026-03-05 08:00
- zadanie 3 (C SNLT wt 03.03 (wcześniej niż powiązanie)): start = Tue 2026-03-03 08:00
- zadanie 3 (C SNLT wt 03.03 (wcześniej niż powiązanie)): koniec = Tue 2026-03-03 17:00
- zadanie 5 (D FNLT pt 13.03 (później)): koniec = Thu 2026-03-05 17:00
- zadanie 6 (E FNLT wt 03.03 17:00 (wcześniej)): start = Tue 2026-03-03 08:00
- zadanie 6 (E FNLT wt 03.03 17:00 (wcześniej)): koniec = Tue 2026-03-03 17:00

### 07_ograniczenia_fnet

FNET: koniec nie wcześniej niż data. B(2d) z FNET pt 13.03 17:00 (przesuwa start do przodu?) i C z FNET we wcześniej niż wynika z powiązań.

Silnik przewiduje:

- zadanie 2 (B FNET pt 13.03 17:00): start = Thu 2026-03-12 08:00
- zadanie 2 (B FNET pt 13.03 17:00): koniec = Fri 2026-03-13 17:00
- zadanie 3 (C FNET śr 04.03 (wcześniej)): start = Tue 2026-03-03 08:00
- zadanie 3 (C FNET śr 04.03 (wcześniej)): koniec = Wed 2026-03-04 17:00

### 08_alap

ALAP: B(2d) bez poprzedników, ale jest poprzednikiem D, który czeka na długie A(5d). Czy B ląduje tuż przed D (trzeci przebieg)?

Silnik przewiduje:

- zadanie 2 (B 2d ALAP): start = Thu 2026-03-05 08:00
- zadanie 2 (B 2d ALAP): koniec = Fri 2026-03-06 17:00
- zadanie 3 (D po A i B): start = Mon 2026-03-09 08:00

### 09_snet_weekend_i_kamienie

Zadania/kamienie milowe z SNET w SOBOTĘ (czas wolny) i kamień milowy zaraz po zadaniu (zero-czasowe add na granicy). Czy daty zostają surowe (G-17), czy są dosuwane do poniedziałku?

Silnik przewiduje:

- zadanie 1 (A 1d SNET sob 07.03 10:00): start = Sat 2026-03-07 10:00
- zadanie 1 (A 1d SNET sob 07.03 10:00): koniec = Mon 2026-03-09 17:00
- zadanie 2 (K kamień SNET sob 10:00): start = Sat 2026-03-07 10:00
- zadanie 2 (K kamień SNET sob 10:00): koniec = Mon 2026-03-09 17:00
- zadanie 4 (K po B (pon 17:00)): start = Mon 2026-03-02 17:00
- zadanie 5 (C po kamieniu): start = Tue 2026-03-03 08:00

### 10_kalendarze_mieszane

Różne kalendarze zadań. (1->2) A w 6-dniowym -> B w standardowym, lag 0: czy B dostaje start w SOBOTĘ? (silnik: tak, sob 07.03 08:00, mimo że jego kalendarz nie pracuje). (3->4) lag 1d liczony w kalendarzu POPRZEDNIKA.

Silnik przewiduje:

- zadanie 2 (B (std) 2d, FS+0): start = Sat 2026-03-07 08:00
- zadanie 2 (B (std) 2d, FS+0): koniec = Tue 2026-03-10 17:00
- zadanie 4 (D (std) 2d, FS+1d): start = Mon 2026-03-09 08:00
- zadanie 4 (D (std) 2d, FS+1d): koniec = Tue 2026-03-10 17:00

### 11_kalendarz_zasobu

G-04/R-RES-02: zadanie BEZ własnego kalendarza z zasobem, który ma kalendarz ze świętem (śr 04.03): zadanie 1 powinno ominąć środę. Zadanie 2 ma własny kalendarz STANDARD + ten zasób -> przecięcie. Zadanie 3 bez zasobu (kontrola).

Silnik przewiduje:

- zadanie 1 (Bez kalendarza, z zasobem): koniec = Thu 2026-03-05 17:00
- zadanie 2 (Własny kalendarz + zasób): koniec = Thu 2026-03-05 17:00
- zadanie 3 (Kontrola bez zasobu): koniec = Wed 2026-03-04 17:00

### 12_swieta_w_dlugim_zadaniu_0

Rozbieżność M (44 d vs 43 d): zadanie 300 h w podsumowaniu z 0 świętami (środy 11, 18, 25.03). Odczytaj w ProjectLibre CZAS TRWANIA PROJEKTU (Project Information -> Statistics, jak 'Scheduled ... days' w zlotaM.csv) i koniec. Hipoteza: exceptionDurationDifference liczy tylko część świąt przy przeskakiwaniu pełnych tygodni, więc oryginał pokaże więcej dni niż silnik.

Silnik przewiduje:

- CAŁY PROJEKT: czas trwania [dni] = 37.5 (jak liczy compare_reference.py)
- zadanie 1 (Podsumowanie (0 świąt)): czas_trwania_dni = 37.5
- zadanie 1 (Podsumowanie (0 świąt)): koniec = Wed 2026-04-22 13:00
- zadanie 2 (Zadanie 300h (7,5 tyg.)): koniec = Wed 2026-04-22 13:00

### 13_swieta_w_dlugim_zadaniu_1

Rozbieżność M (44 d vs 43 d): zadanie 300 h w podsumowaniu z 1 świętami (środy 11, 18, 25.03). Odczytaj w ProjectLibre CZAS TRWANIA PROJEKTU (Project Information -> Statistics, jak 'Scheduled ... days' w zlotaM.csv) i koniec. Hipoteza: exceptionDurationDifference liczy tylko część świąt przy przeskakiwaniu pełnych tygodni, więc oryginał pokaże więcej dni niż silnik.

Silnik przewiduje:

- CAŁY PROJEKT: czas trwania [dni] = 37.5 (jak liczy compare_reference.py)
- zadanie 1 (Podsumowanie (1 świąt)): czas_trwania_dni = 37.5
- zadanie 1 (Podsumowanie (1 świąt)): koniec = Thu 2026-04-23 13:00
- zadanie 2 (Zadanie 300h (7,5 tyg.)): koniec = Thu 2026-04-23 13:00

### 14_swieta_w_dlugim_zadaniu_2

Rozbieżność M (44 d vs 43 d): zadanie 300 h w podsumowaniu z 2 świętami (środy 11, 18, 25.03). Odczytaj w ProjectLibre CZAS TRWANIA PROJEKTU (Project Information -> Statistics, jak 'Scheduled ... days' w zlotaM.csv) i koniec. Hipoteza: exceptionDurationDifference liczy tylko część świąt przy przeskakiwaniu pełnych tygodni, więc oryginał pokaże więcej dni niż silnik.

Silnik przewiduje:

- CAŁY PROJEKT: czas trwania [dni] = 37.5 (jak liczy compare_reference.py)
- zadanie 1 (Podsumowanie (2 świąt)): czas_trwania_dni = 37.5
- zadanie 1 (Podsumowanie (2 świąt)): koniec = Fri 2026-04-24 13:00
- zadanie 2 (Zadanie 300h (7,5 tyg.)): koniec = Fri 2026-04-24 13:00

### 15_swieta_w_dlugim_zadaniu_3

Rozbieżność M (44 d vs 43 d): zadanie 300 h w podsumowaniu z 3 świętami (środy 11, 18, 25.03). Odczytaj w ProjectLibre CZAS TRWANIA PROJEKTU (Project Information -> Statistics, jak 'Scheduled ... days' w zlotaM.csv) i koniec. Hipoteza: exceptionDurationDifference liczy tylko część świąt przy przeskakiwaniu pełnych tygodni, więc oryginał pokaże więcej dni niż silnik.

Silnik przewiduje:

- CAŁY PROJEKT: czas trwania [dni] = 37.5 (jak liczy compare_reference.py)
- zadanie 1 (Podsumowanie (3 świąt)): czas_trwania_dni = 37.5
- zadanie 1 (Podsumowanie (3 świąt)): koniec = Mon 2026-04-27 13:00
- zadanie 2 (Zadanie 300h (7,5 tyg.)): koniec = Mon 2026-04-27 13:00

### 16_lag_elapsed_i_ujemny

Lag ELAPSED (zegarowy, 1 dzień = 24 h) i ujemny (zakładka -1d). Czy B startuje po 24 h kalendarzowych, a C przed końcem A?

Silnik przewiduje:

- zadanie 2 (B FS+1 edzień): start = Thu 2026-03-05 08:00
- zadanie 3 (C FS-1d (zakładka)): start = Tue 2026-03-03 08:00
- zadanie 3 (C FS-1d (zakładka)): koniec = Tue 2026-03-03 17:00

### 17_koszty_zasoby

Koszty: praca vs materiał, koszt użycia, koszt stały, jednostki 50%/300%. Porównaj kolumny praca_h i koszt.

Silnik przewiduje:

- zadanie 1 (8h, Programista 100%): koszt = 850
- zadanie 2 (8h, materiał x3): koszt = 75
- zadanie 3 (16h, koszt stały 500, Programista 50%): koszt = 1325
- zadanie 4 (8h, Programista + materiał): koszt = 900
- zadanie 1 (8h, Programista 100%): praca_h = 8
- zadanie 2 (8h, materiał x3): praca_h = 0

### 18_kalendarz_24h

G-20: kalendarz 24 h (00:00-24:00, zapis 00:00-00:00). Zadanie 30 h w kalendarzu 24 h i następne 12 h po nim.

Silnik przewiduje:

- zadanie 1 (30h w kalendarzu 24h): start = Mon 2026-03-02 08:00
- zadanie 1 (30h w kalendarzu 24h): koniec = Tue 2026-03-03 14:00
- zadanie 2 (12h po nim): start = Tue 2026-03-03 14:00
- zadanie 2 (12h po nim): koniec = Wed 2026-03-04 02:00

### 19_podsumowanie_powiazanie_w_srodku

Zależność wchodząca i wychodząca ze ŚRODKA podsumowania: S{c1,c2}, T zależy od c1, c2 zależy od T. Kolejność przeliczania i daty rodzica.

Silnik przewiduje:

- zadanie 1 (S): start = Mon 2026-03-02 08:00
- zadanie 1 (S): koniec = Mon 2026-03-09 17:00
- zadanie 3 (c2 1d (po T)): start = Mon 2026-03-09 08:00
- zadanie 4 (T 3d (po c1, poza S)): start = Wed 2026-03-04 08:00
- zadanie 4 (T 3d (po c1, poza S)): koniec = Fri 2026-03-06 17:00

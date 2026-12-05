# Proces wykorzystania AI w projekcie RE:LEGACY

## 1. Podział ról i zarządzanie kontekstem (200k LOC)
- Izolacja katalogu `legacy-java/` (tylko do odczytu dla `legacy-tracer` i `diff-investigator`) od czystego repozytorium `new-engine/`.
- Tablica przekaźnikowa `docs/STATUS.md` umożliwiająca płynne przełączanie między 4 kontami Claude Pro bez utraty stanu.
- Połączenie dyscypliny Karpathy Guidelines + Ponytail przy implementacji nowego silnika.

## 2. Co AI przyspieszyło, a gdzie zawiodło
- **Co zadziałało:** *(uzupełnić konkretnymi przykładami z sesji)*
- **Gdzie AI zawiodło / halucynowało i jak to zweryfikowano:** *(uzupełnić przykładami wyłapanymi przez testy różnicowe)*

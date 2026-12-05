# Architektura systemu (ProjectLibre 1.9.8 vs Nowe Rozwiązanie)

## 1. Architektura oryginalnego ProjectLibre 1.9.8
- Główne pakiety domenowe: *(do uzupełnienia przez `legacy-tracer`)*
- Warstwa UI (Swing) i miejsca sprzężenia z logiką obliczeń: *(do uzupełnienia)*
- Główny przepływ przeliczania harmonogramu (pipeline): *(do uzupełnienia)*

## 2. Architektura nowego rozwiązania (`new-engine/`)
- `src/engine/` — deterministyczny silnik obliczeniowy (zero zależności od UI i I/O)
- `src/io/` — parser plików XML MS Project / ProjectLibre oraz eksporter CSV
- `src/ui/` — lekki interfejs webowy (tabela zadań, wykres Gantta, wyróżnienie ścieżki krytycznej, eksport CSV)

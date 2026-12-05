# Model danych i przepływ obliczeń

## Encje domenowe
- **Project:** data startu (`projectStart`), domyślny kalendarz, tryb harmonogramowania (`startFromStart` / `finishFromFinish`).
- **Task:** `uid`, `id`, `name`, `outlineLevel`, `isSummary`, `isMilestone`, `durationMinutes`, `workMinutes`, `calendarId`, `constraintType`, `constraintDate`, `start`, `finish`, `earlyStart`, `earlyFinish`, `lateStart`, `lateFinish`, `totalSlackMinutes`, `freeSlackMinutes`, `isCritical`, `cost`.
- **Dependency:** `predecessorUid`, `successorUid`, `type` (`FS`, `SS`, `FF`, `SF`), `lagMinutes`.
- **Calendar:** tygodniowe okna robocze + wyjątki (święta, niestandardowe dni pracy).
- **Resource & Assignment:** stawki (`standardRate`, `overtimeRate`, `costPerUse`), jednostki przydziału, koszty.

## Kolejność przeliczania w ProjectLibre 1.9.8
*(do uzupełnienia na podstawie `legacy-java/` przez `legacy-tracer`)*

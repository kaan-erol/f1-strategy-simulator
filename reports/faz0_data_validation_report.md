# Phase 0 - Data Validation Report

FastF1 data quality check for the 2026 season's 9 completed races.

| # | Race | Sprint? | Status | Drivers | Laps | Pit stops | TrackStatus codes |
|---|---|---|---|---|---|---|---|
| 1 | Australian Grand Prix | No | ATTENTION | 20 | 1006 | 33 | 1, 2, 6, 7 |
| 2 | Chinese Grand Prix | Yes | ATTENTION | 18 | 920 | 21 | 1, 2, 4 |
| 3 | Japanese Grand Prix | No | CLEAN | 22 | 1107 | 30 | 1, 2, 4 |
| 4 | Miami Grand Prix | Yes | CLEAN | 22 | 1040 | 24 | 1, 2, 4 |
| 5 | Canadian Grand Prix | Yes | ATTENTION | 21 | 1211 | 36 | 1, 2, 6, 7 |
| 6 | Monaco Grand Prix | No | CLEAN | 22 | 1452 | 89 | 1, 2, 4, 5 |
| 7 | Barcelona Grand Prix | No | ATTENTION | 22 | 1236 | 53 | 1, 2, 6, 7 |
| 8 | Austrian Grand Prix | No | CLEAN | 22 | 1339 | 44 | 1, 2, 6, 7 |
| 9 | British Grand Prix | Yes | CLEAN | 22 | 1113 | 52 | 1, 2, 4, 6, 7 |

## Details

### 1. Australian Grand Prix - ATTENTION
- 2 driver(s) (number: 81, 27) failed the lap-accuracy check - all their laps are marked 'inaccurate' and should be excluded from the degradation regression (other drivers unaffected)

### 2. Chinese Grand Prix - ATTENTION
- 4 driver(s) (number: 81, 1, 5, 23) failed the lap-accuracy check - all their laps are marked 'inaccurate' and should be excluded from the degradation regression (other drivers unaffected)
- (note) Driver 12 completed the race distance 00:00.022000 before the recorded end of the session. (harmless timing discrepancy, doesn't affect lap data)

### 3. Japanese Grand Prix - CLEAN
No issues found.

### 4. Miami Grand Prix - CLEAN
No issues found.
- (note) Driver 12 completed the race distance 00:00.027000 before the recorded end of the session. (harmless timing discrepancy, doesn't affect lap data)

### 5. Canadian Grand Prix - ATTENTION
- 1 driver(s) (number: 41) failed the lap-accuracy check - all their laps are marked 'inaccurate' and should be excluded from the degradation regression (other drivers unaffected)

### 6. Monaco Grand Prix - CLEAN
No issues found.

### 7. Barcelona Grand Prix - ATTENTION
- 21 laps missing TyreLife data
- (note) Fixed incorrect tyre stint information for driver '87' (auto-corrected by FastF1)

### 8. Austrian Grand Prix - CLEAN
No issues found.
- (note) Driver 63 completed the race distance 00:00.530000 before the recorded end of the session. (harmless timing discrepancy, doesn't affect lap data)

### 9. British Grand Prix - CLEAN
No issues found.

## Summary
- Clean: 5 races - Japanese Grand Prix, Miami Grand Prix, Monaco Grand Prix, Austrian Grand Prix, British Grand Prix
- Needs attention: 4 races - Australian Grand Prix, Chinese Grand Prix, Canadian Grand Prix, Barcelona Grand Prix
- Unusable: 0 races - -

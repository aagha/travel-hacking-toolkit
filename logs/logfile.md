# Travel Project Log

## 20260722

### ~00:30 — Biz award monitor built
- Built `scripts/monitor_biz_london.py` — polls Seats.aero every 8h for SFO/OAK/SJC->LHR/LGW biz class under 85K/pp with 2+ seats, emails HTML alerts via Gmail SMTP
- 17 pytest tests for filter, state, email, API logic
- Cron installed (`0 */8 * * *`), replaces `at` scheduling
- Git committed: monitor, tests, PRD, .gitignore
- Key fix: Seats.aero blocks Python urllib UA, added Mozilla header
- Key fix: email config reads from `~/.pi/email-config.json` smtp object

## 20260928

### ~16:17 — Two-month-old merge resolved and committed
- The repo had been sitting mid-merge since 2026-07-24: `main` diverged, 2 local commits against 10 upstream ones, with `.gitignore` the only conflict (`UU`)
- Resolution: both sides had only **appended** rules and neither removed any, so both blocks are kept -- HEAD's biz-monitor runtime state (`logs/biz-monitor.log`, `data/biz-monitor-state.json`, `state.json`) and `.pi/`, plus upstream's `trips/logs/`. CRLF line endings preserved, so the diff is the rules themselves
- Merge commit `6d3ad20`. Brings in the trip-log skill, the gardening skill, Atmos/Qantas/ANA partner-award data with 7 new sweet spots, decision sequences in points-valuations and transfer-bonuses, and the MCP guardrail fix in fallback-and-resilience
- Branch is now ahead of `origin/main` by 3, behind 0. **Not pushed**: `origin` is `borski/travel-hacking-toolkit` (upstream's own repo, not a fork), so publishing the 3 local commits needs write access there or a fork plus a PR. Untested and not attempted

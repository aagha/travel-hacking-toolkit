# Travel Project Log

## 20260722

### ~00:30 — Biz award monitor built
- Built `scripts/monitor_biz_london.py` — polls Seats.aero every 8h for SFO/OAK/SJC->LHR/LGW biz class under 85K/pp with 2+ seats, emails HTML alerts via Gmail SMTP
- 17 pytest tests for filter, state, email, API logic
- Cron installed (`0 */8 * * *`), replaces `at` scheduling
- Git committed: monitor, tests, PRD, .gitignore
- Key fix: Seats.aero blocks Python urllib UA, added Mozilla header
- Key fix: email config reads from `~/.pi/email-config.json` smtp object

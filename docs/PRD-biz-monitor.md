# PRD: Business Class Award Monitor

**Author:** HAL (via travel-hacker agent)
**Date:** 2026-07-21
**Duration:** 3 days (9 runs, every 8 hours)

---

## 1. Problem

User wants business class awards for 2 on SFO/OAK/SJC → LHR, Sep 2-8 2026, under 85K miles/pp, bookable with Bilt/Chase UR/Capital One Venture X. Saver biz is scarce -- needs automated polling to catch seats when released.

## 2. Requirements

### Functional

1. Poll Seats.aero every 8 hours for business class awards
2. Check all 8 programs reachable from user's points (united, aeroplan, flyingblue, virginatlantic, british, alaska, qatar, turkish)
3. Filter: biz class under 85K miles/pp, 2+ seats
4. Email alert when favorable pricing appears (date, program, miles, taxes, seats, airline, booking link)
5. Track alerted awards in state file (no duplicate alerts)
6. Show run number and remaining runs ("Run 3/9, 6 remaining")
7. Log each run
8. Self-reschedule via `at` (skip on run 9/9)

### Non-functional

- **Ponytail:** minimal, stdlib only, no frameworks, no classes
- **TDD:** tests written first, code to pass them second
- **Idempotent:** state file prevents duplicates
- **Fail-stop:** log API errors, continue, don't block

## 3. Architecture

Single Python script. No bash wrapper, no multi-file orchestration.

```
scripts/monitor-biz-london.py
  ├── query_seats_aero() → list of matching awards
  ├── filter_favorable()  → biz < 85K miles, seats >= 2
  ├── check_state()       → skip previously alerted
  ├── send_email()        → Gmail SMTP via smtplib
  ├── update_state()      → write seen_ids to JSON
  ├── schedule_next()     → subprocess.run(['at', 'now', '+', '8', 'hours'])
  └── main()              → orchestrates all of above, prints run banner
```

| File | Role |
|------|------|
| `scripts/monitor-biz-london.py` | Everything: query, filter, email, reschedule |
| `tests/test_biz_monitor.py` | Pytest tests (written first) |
| `data/biz-monitor-state.json` | State: run_number, seen_ids, last_run_at (auto-created) |
| `logs/biz-monitor.log` | Append-only run log |

## 4. Seats.aero API

```
GET /partnerapi/search
  ?origin_airport=SFO,OAK,SJC
  &destination_airport=LHR,LGW
  &start_date=2026-09-02
  &end_date=2026-09-08
  &cabins=business
  &include_filtered=true
  &sources={one program at a time}
```

## 5. Threshold

- Miles: < 85,000/pp
- Seats: >= 2
- Cabin: business (J)

## 6. Email

- SMTP: smtp.gmail.com:587 via Python stdlib `smtplib`
- Creds: read from `~/.pi/email-config.json`
- Subject: `Biz award alert: SFO->LHR {date} -- {miles}mi + ${tax}`

## 7. Schedule & run tracking

```bash
# First launch:
source .env && python3 scripts/monitor-biz-london.py 1 9

# Script self-reschedules via at (except when run_number == total_runs):
echo "source .env && python3 scripts/monitor-biz-london.py {n+1} 9" | at now + 8 hours
```

Run banner: `=== Biz Monitor Run 3/9 (6 remaining) ===`

## 8. Out of Scope

- Hotel search (deferred)
- Cash price comparison
- Programs not reachable (Amex, Delta, AA)
- Persistence beyond 3 days

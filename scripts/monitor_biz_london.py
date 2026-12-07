#!/usr/bin/env python3
"""Monitor Seats.aero for biz class awards SFO/OAK/SJC -> LHR. Self-reschedules via at(1)."""

import json, logging, os, smtplib, subprocess, sys, time, urllib.error, urllib.request
from email.mime.text import MIMEText

BASE_URL = "https://seats.aero/partnerapi"
ORIGINS = "SFO,OAK,SJC"
DEST = "LHR,LGW"
START = "2026-09-02"
END = "2026-09-08"
SOURCES = ["united", "aeroplan", "flyingblue", "virginatlantic",
           "british", "alaska", "qatar", "turkish"]
THRESHOLD = 85000
MIN_SEATS = 2

DEFAULT_STATE = "data/biz-monitor-state.json"
DEFAULT_LOG = "logs/biz-monitor.log"
EMAIL_CFG = os.path.expanduser("~/.pi/email-config.json")


def build_url(source, api_key):
    return (f"{BASE_URL}/search?origin_airport={ORIGINS}"
            f"&destination_airport={DEST}"
            f"&start_date={START}&end_date={END}"
            f"&cabins=business&sources={source}"
            f"&include_filtered=true"
            f"&order_by=lowest_mileage&take=100")


def query_seats_aero(source, api_key):
    url = build_url(source, api_key)
    headers = {
        "Partner-Authorization": api_key,
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def filter_favorable(awards):
    out = []
    for a in awards:
        if not a.get("JAvailable") and not a.get("JAvailableRaw"):
            continue
        miles_raw = a.get("JMileageCostRaw") or a.get("JMileageCost") or "0"
        seats_raw = a.get("JRemainingSeatsRaw") or a.get("JRemainingSeats") or 0
        miles = int(miles_raw)
        seats = int(seats_raw)
        if miles > 0 and miles < THRESHOLD and seats >= MIN_SEATS:
            out.append(a)
    return out


def award_id(award):
    return f"{award['Date']}|{award.get('Route',{}).get('OriginAirport','?')}|{award.get('Route',{}).get('DestinationAirport','?')}|{award['Source']}|{award.get('JMileageCost') or award.get('JMileageCostRaw','0')}"


def read_state(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"run_number": 0, "seen_ids": [], "last_run_at": ""}


def write_state(state, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(state, f, indent=2)


def check_state(aid, state):
    return aid not in state["seen_ids"]


def update_state(award, state, path):
    state["seen_ids"].append(award_id(award))
    state["last_run_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    write_state(state, path)


def email_subject(award, run_number=None, total_runs=None):
    miles = award.get("JMileageCost") or award.get("JMileageCostRaw", "?")
    tax_cents = award.get("JTotalTaxes") or award.get("JTotalTaxesRaw", 0)
    tax = int(tax_cents) // 100
    return (f"Biz award alert: {award.get('Route',{}).get('OriginAirport','?')}"
            f"->{award.get('Route',{}).get('DestinationAirport','?')}"
            f" {award['Date']} -- {miles}mi + ${tax}")


def email_body(award, run_number=None, total_runs=None):
    r = award.get("Route", {})
    miles = award.get("JMileageCost") or award.get("JMileageCostRaw", "?")
    tax_cents = award.get("JTotalTaxes") or award.get("JTotalTaxesRaw", 0)
    tax = int(tax_cents) // 100
    seats = award.get("JRemainingSeats") or award.get("JRemainingSeatsRaw", "?")
    airlines = award.get("JAirlines") or award.get("JAirlinesRaw", "")
    direct = "DIRECT" if (award.get("JDirect") or award.get("JDirectRaw")) else ""

    rows = [
        ("Date", award["Date"]),
        ("Route", f"{r.get('OriginAirport','?')} -> {r.get('DestinationAirport','?')}"),
        ("Class", "Business (J)"),
        ("Program", award["Source"]),
        ("Miles", f"{miles}/pp  |  {int(miles) * 2:,} total"),
        ("Taxes", f"${tax}/pp  |  ${tax * 2:,} total"),
        ("Seats", str(seats)),
        ("Airlines", airlines.replace(",", ", ")),
        ("Stops", "Nonstop" if direct else "1+ stops"),
        ("Seats.aero", f"https://seats.aero/?route={r.get('OriginAirport','?')}-{r.get('DestinationAirport','?')}&date={award['Date']}"),
    ]
    body = "".join(f"<b>{k}:</b> {v}<br>" for k, v in rows)
    if run_number and total_runs:
        body = f"<b>Run {run_number}/{total_runs} ({total_runs - run_number} remaining)</b><br><br>" + body
    return body


def send_email(award, email_cfg, run_number=None, total_runs=None):
    to = email_cfg.get("email")
    if not to:
        logging.warning("No email configured, skipping alert")
        return
    html_body = email_body(award, run_number, total_runs)
    msg = MIMEText(html_body, "html")
    msg["Subject"] = email_subject(award, run_number, total_runs)
    msg["From"] = to
    msg["To"] = to
    pw = email_cfg.get("password", "")
    try:
        s = smtplib.SMTP("smtp.gmail.com", 587)
        s.starttls()
        s.login(to, pw)
        s.send_message(msg)
        s.quit()
    except Exception as e:
        logging.error("Email send failed: %s", e)


CRON_ID = "biz-monitor-london"


def crontab_entries():
    """Return current crontab lines, minus any from this tool."""
    try:
        out = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        lines = out.stdout.splitlines() if out.returncode == 0 else []
        return [l for l in lines if CRON_ID not in l]
    except Exception:
        return []


def install_cron():
    # __file__, not sys.argv[0]: under pytest argv[0] is pytest's own __main__.py,
    # and running the test suite installed a cron line that ran pytest every 8h.
    script = os.path.abspath(__file__)
    cwd = os.getcwd()
    # set -a: a plain assignment in a sourced file is a shell variable, not an
    # exported one, so without it python never sees the key. Found 2026-12-06:
    # every cron run logged "SEATS_AERO_API_KEY not set" and still exited 0.
    cron_line = (f"0 */8 * * * cd {cwd} && set -a && . {cwd}/.env && set +a && "
                 f"python3 {script} --cron 2>&1")
    lines = crontab_entries() + [f"# {CRON_ID}", cron_line]
    proc = subprocess.run(["crontab"], input="\n".join(lines) + "\n",
                          text=True, capture_output=True)
    if proc.returncode != 0:
        logging.error("Cron install failed: %s", proc.stderr)
    else:
        logging.info("Cron job installed (every 8h)")


def remove_cron():
    lines = crontab_entries()
    if not lines:
        return
    proc = subprocess.run(["crontab"], input="\n".join(lines) + "\n",
                          text=True, capture_output=True)
    if proc.returncode == 0:
        logging.info("Cron job removed")


def schedule_next(run_number, total_runs):
    if run_number == 1:
        install_cron()
    elif run_number >= total_runs:
        remove_cron()


def load_email_cfg(path):
    try:
        raw = json.load(open(path))
        profiles = raw.get("profiles", {})
        active = raw.get("activeProfile", "default")
        profile = profiles.get(active, {})
        smtp = profile.get("smtp", {})
        return {
            "email": smtp.get("user", ""),
            "password": smtp.get("password", ""),
        }
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def main(run_number, total_runs, state_path=None, log_path=None, api_key=None, email_cfg=None, no_schedule=False):
    if state_path is None:
        state_path = DEFAULT_STATE
    if log_path is None:
        log_path = DEFAULT_LOG

    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    logging.basicConfig(
        filename=log_path, level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s")
    logging.info("=== Biz Monitor Run %d/%d (%d remaining) ===",
                 run_number, total_runs, total_runs - run_number)
    print(f"=== Biz Monitor Run {run_number}/{total_runs} ({total_runs - run_number} remaining) ===")

    if api_key is None:
        api_key = os.environ.get("SEATS_AERO_API_KEY", "")
    if not api_key:
        logging.error("SEATS_AERO_API_KEY not set")
        print("ERROR: SEATS_AERO_API_KEY not set")
        return 1

    if email_cfg is None:
        email_cfg = load_email_cfg(EMAIL_CFG)

    state = read_state(state_path)
    state["run_number"] = run_number
    write_state(state, state_path)

    for source in SOURCES:
        try:
            data = query_seats_aero(source, api_key)
            awards_checked = 0
            for award in data.get("data", []):
                aid = award_id(award)
                if not check_state(aid, state):
                    continue
                favorable = filter_favorable([award])
                if favorable:
                    send_email(favorable[0], email_cfg, run_number, total_runs)
                    update_state(favorable[0], state, state_path)
                    logging.info("ALERT %s %smi %s seats",
                                 award["Date"], award.get("JMileageCost","?") or award.get("JMileageCostRaw","?"),
                                 award.get("JRemainingSeats") or award.get("JRemainingSeatsRaw","?"))
                awards_checked += 1
            logging.info("%s: %d awards checked", source, awards_checked)
        except Exception as e:
            logging.error("%s query failed: %s", source, e)

    if not no_schedule:
        schedule_next(run_number, total_runs)


if __name__ == "__main__":
    if "--cron" in sys.argv:
        state = read_state(DEFAULT_STATE)
        run = state.get("run_number", 0) + 1
        total = 9
        if run > total:
            remove_cron()
            sys.exit(0)
        sys.exit(main(run, total, no_schedule=True) or 0)
    elif len(sys.argv) >= 3:
        main(int(sys.argv[1]), int(sys.argv[2]))
    else:
        print(f"Usage: {sys.argv[0]} <run_number> <total_runs>")
        print(f"       {sys.argv[0]} --cron")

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

## 20261030

### ~09:10 -- Toolkit wired into pi
- `pi` cannot use this repo's plugin install commands (`/plugin marketplace add` and `codex plugin marketplace add` are Claude Code / Codex only). Wired it by hand instead.
- `.pi/settings.json` fixed: `skills: ["skills"]` resolved from the `.pi/` directory, so it pointed at a folder that does not exist. Now `["../skills"]`, which loads all 48 skills when pi runs inside `projects/travel/`.
- `.pi/mcp.json` added: skiplagged, kiwi, trivago, ferryhopper (HTTP), airbnb (npx stdio). All 5 connect, 23 tools, exposed through codemode so they cost little context. LiteAPI left out, needs a key.
- Verified Seats Aero: `GET /partnerapi/routes?source=united` returns 200 with the key already exported in `~/.bashrc`.
- Limit: 10 skills call `agent-browser`, which is not installed. 7 are Docker-based and need site logins. `.pi/` is gitignored here, so this wiring is local to each machine and must be redone on X1.

### ~12:45 -- agent-browser installed, pointed at system Chrome
- `npm i -g agent-browser` (v0.41.0, vercel-labs). It **auto-detected** Google Chrome 156 at `/usr/bin/google-chrome` and its profile at `~/.config/google-chrome`, so `agent-browser install` (the ~200MB Chromium download) is not needed and `AGENT_BROWSER_EXECUTABLE_PATH` is not needed either.
- `agent-browser doctor`: 9 pass, 0 warn, 0 fail; headless launch in 1.46s.
- Tested both skills that require it. `google-flights`: real prices returned ($459 SFO-NRT one-way, Dec 5). `seatmaps`: form fields resolve as refs, matches the SKILL.md flow.
- Reusable option if a real login is ever needed: `agent-browser --profile Default` (close Chrome first, since the profile locks) or `--remote-debugging-port` + `agent-browser connect <port>`.
- Not installed by choice: the 5 stealth skills (Amex, Chase, AA, Southwest, VRBO) need Patchright + Docker, which agent-browser cannot replace.

### ~13:05 -- pi setup written into README, agent-browser added to the KB
- Added a `## Running this with pi` section to `README.md`: the two `.pi/` files, the skills path fix, the `agent-browser` requirement, and the headless-versus-`--profile Default` note. README is upstream-tracked, so this is another local-only commit and the next `git pull` may conflict on it.
- KB: new `agent-browser` entry under `### Browser Automation` marked `#installed`, plus a Quick Actions row and a domain-index mention. Approved before writing.

### ~13:30 -- Reward program filter written into CLAUDE.md
- Aurangzeb confirmed the three transferable currencies: Capital One Venture X (CapOne Miles), Chase Sapphire Preferred (UR), Bilt Rewards. No Amex MR, no Citi TY.
- New `## Reward Programs: Filter Every Recommendation Through These` section in `CLAUDE.md`, placed before `## Tools at Your Disposal`. Lists each card's reachable programs with transfer ratios, names the programs that are out of play, and lists the shared ground (Aeroplan, Flying Blue, BA, Emirates) so a search starts from reachable programs instead of Seats.aero output.
- Step 2 of the points proactive behavior now points at that table.
- Why: the same-day BUR-SFO search surfaced Velocity 8,500-mile space, the cheapest option on the board, and it was not reachable from any card he holds. The filter exists to stop that being presented as a playable option.
- Commit is local only. `origin` is `borski/travel-hacking-toolkit`, so there is no push here.

### ~13:45 -- direct-only search default added to CLAUDE.md
- New `## Search Defaults` section above `## Reward Programs`: direct only by default, `only_direct_flights=true` on every Seats.aero call, connections offered only as a labelled fallback after stating no nonstop exists; one-way by default on same-day and domestic queries; seats.aero cache age stated per row on same-day travel.
- Reason: the BUR-SFO and BUR-OAK searches both returned connections mixed into the same table (Qantas via LAX, Alaska via SEA) and none were wanted.

### ~16:50 -- seats.aero key moved out of .bashrc, website access abandoned
- `SEATS_AERO_API_KEY` removed from `~/.bashrc:283` at request. Backup: `.archive/bashrc-20261030-164257-pre-seats-key-removal` (workspace archive). `.bashrc` now has 0 references and passes `bash -n`.
- The value is identical to `projects/travel/.env:5` (sha256 prefix `a1d63fc2501c`, 31 chars, `pro_` prefix), so that `.env` is now the only copy. New shells no longer inherit the key; calls must `set -a; . ./.env`.
- Confirmed on the Partner API that `only_direct_flights=true` works on this Pro key (7 rows -> 4, dropping the connecting Alaska, American and Qantas space). The direct filter is a schema parameter, not a separately sold feature; the API key itself is the Pro entitlement.
- Website login through a fresh `--profile` agent-browser session hit a Cloudflare block on seats.aero/login. Fingerprint block, not an IP ban: plain `curl` to seats.aero returned 200 at the same time and the API answered 200. The 54M profile was moved to `.archive/agent-browser-profile-seats-20261030`. Rule adopted: the Partner API is the only way to touch seats.aero from here.
- `POST /partnerapi/live` is refused for a Pro key ("requires a commercial agreement"), so same-day award data is always cached, 3h to 2d old in this session's results.

### ~17:05 -- `.env` sync documented; decision to leave secrets travelling
- Found that `.gitignore` gives no protection on the sync path: `PRUNE_RSYNC` in `scripts/sync-lib.sh` excludes `node_modules/`, `.git/`, `.venv*`, `.next/`, `__pycache__/`, `.pytest_cache/` and five named paths, but not `.env`. rsync does not read `.gitignore`.
- Verified on the peer: `projects/travel/.env` is present on X1 with the same sha256 (`230154c9b1dc`) and the same mtime (2026-07-21 21:38) as here. It has been syncing since July. Ten `.env` files sit inside the synced tree.
- Decision (Aurangzeb, 2026-10-30): leave it. Secrets in `.env` travel to both machines by design; the alternative costs a per-machine key setup plus hand-deleting the peer's copies, since deletions never propagate.
- `README.md` corrected: the old "API keys are per machine" line was true only for shell-rc exports. It now separates the two cases -- `.env` syncs, newest mtime wins, no conflict prompt; `~/.bashrc` exports do not sync.
- Live risk recorded, not fixed: editing `.env` on one machine then syncing from the other overwrites it silently.

# Public sports score feed

Compact, public, read-only sports fixtures, schedules and results. This repository does not contain any personal preferences, health data, location, credentials, private research, or client scripts.

The normalized JSON is at [scoreboard.json](https://raw.githubusercontent.com/v2burke/sports-score-feed/main/scoreboard.json). Coverage: NFL, MLB, Double-A baseball, FBS college football, men's NCAA basketball and college baseball, English Premier League, UEFA Champions League, FA Cup, League Cup.

Schema 1: asOf and individual source/game stamps are UTC epoch milliseconds. Dates are yesterday/today/tomorrow on America's Eastern calendar. The sources object contains distinct source snapshots; deduplicate games by ID and keep the newest stamp. Stale sources retain their original stamp and failed sources are listed. Standings includes applicable explicit provider ranks with timestamps and seasons. Scores and links are public facts normalized from ESPN scoreboard and MLB Stats API data; no raw media or provider payloads are republished. No guarantee of real-time service, exhaustive coverage, or provider availability.

The GitHub Actions schedule runs every ten minutes on standard public GitHub-hosted runners. Jobs can be delayed by GitHub, and client/widget refresh timing is separate. Empty/quiet sources are refreshed less frequently. Manually run the workflow from Actions if necessary. Test: python3 -m unittest test_feed.py; refresh locally: python3 fetch_scores.py scoreboard.json.

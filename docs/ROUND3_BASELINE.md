# Round 3 baseline

Everything in this file describes the repository and the machine **before** the
Round 3 changes were applied, so the final report can be compared against a
fixed starting point.

## 1. Repository

| Item | Value |
| --- | --- |
| Branch | `freebuff/896e1c0ba7768433881cbbf3` |
| Base commit | `95f8fee8176c4615adc10e904d12c08786caacce` — "Close round-2 audit gaps in immutability and production security" |
| Working tree at start | about 75 modified or untracked paths from the Round 3 work in progress |
| Python | 3.12.3 in `.venv-fresh` |
| Django | 5.2.19 |

## 2. Services

| Service | Version | Address |
| --- | --- | --- |
| MySQL | 8.0 | unix socket `~/atlas-infra/mysql.sock`, port 3306 |
| Redis | 7.2.5 | 127.0.0.1:6379 |
| Celery | 5.4.0 | broker `redis://127.0.0.1:6379/1` |
| Django dev server | 5.2.19 | 0.0.0.0:8000 |

The MySQL command-line client on this image is unusable (missing
`libncurses.so.5`), so every database check in this round goes through PyMySQL
or the Django ORM.

## 3. Databases

| Database | Purpose | Triggers |
| --- | --- | --- |
| `atlas` | earlier development database | 34 |
| `atlas_r3` | Round 3 development and browser QA | 34 |
| `atlas_fresh` | earlier fresh-install check | 34 |
| `atlas_fresh2` | clean seeded database used for the final live audits | 34 |
| `atlas_test` | pytest database, recreated per run | 34 during tests |
| `atlas_final` | created in this round for the from-zero install check | 34 |

## 4. Round 2 baseline results (for comparison)

| Metric | Round 2 | Round 3 |
| --- | --- | --- |
| pytest | 200 passed | 256 passed |
| Browser journeys | 32 of 32, 212 assertions | 32 of 32, 212 assertions |
| axe serious/critical | 0 | 0 |
| Lighthouse | not measured with a real browser | measured, five pages |
| Bengali catalogue | partial translations | 456 strings, 100% seeded coverage |
| Source ZIP | 626,918 bytes, SHA256 `77c3f541679e26aa5384cadecaa91ac666e466105f936466ab2cb8a560a955ce` | see `docs/ROUND3_FINAL_REPORT.md` |

## 5. Known open items at the start of Round 3

* The browser QA suite had two failing journeys caused by a session leak between
  journeys, not by the application.
* Bengali UI strings existed in Python dictionaries but no completeness report
  had been produced.
* Lighthouse had never been executed successfully on this image.
* The MySQL trigger verification script was new and unproven on a fresh database.
* `robots.txt` had not been compared against the routes the sitemap advertises.
* No Round 3 documents existed.

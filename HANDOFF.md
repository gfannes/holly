codex resume 01a2805a-ed63-7b93-b586-c967809cb51c

# Holly developer handoff

_Last checked 17 December 2026, after making Greed configurable._

Holly is Tuur’s Christmas quiz for five relatives. A Python server on the host laptop runs the game. Players join on iPhone or Android browsers over home Wi-Fi. Tuur controls the pace, explains questions before starting the timer and plays only in Steal or Share. The shared TV view keeps the host’s dashboard private.

## Resume here

1. Read [README.md](README.md) for running a quiz. Use Python 3.10+ and the standard library. The browser assets and QR encoder work offline.
2. **Protect the existing quiz.** The local file `quiz.sqlite3` holds the family’s edited deck, preplay answers, photos, seat tokens and saved sessions. Back it up with the server stopped. Keep it private. For development, run `python3 quiz.py --db /tmp/holly-dev.sqlite3 --port 8766` and use the newly printed host link. A fresh database starts with sample questions.
3. Run the checks below. For a quick manual test, use **Preview → Practice this question**, join one seat in a player tab and use **Fill remaining seats**. This submits random valid answers for every unlocked active seat, even one with a draft. It does not model strategy.
4. For the real quiz, run `python3 quiz.py` from the project directory. The default port is 8765. The host link changes after each restart. Resume existing games from **Saved sessions**.

**Local snapshot.** At the last check, the editable deck had a 30-second reserve and nine entries in this order: Greed, Under the Average, Steal or Share, host rank, Guess the X, leader, own rank, announcement and written response. The host guesses for Greed and Under the Average were still blank. Tuur needs to complete **Play in advance** for both before starting that live deck. Practice allows blanks. The latest multi-select type is available in the editor. No example was inserted into the family deck. Recheck the editor for changes since this snapshot.

## Where to work

| File | Responsibility |
| --- | --- |
| [game.py](game.py) | Question defaults and validation, session state, timeouts, scoring, practice simulation, host preview and role-specific response data. |
| [quiz.py](quiz.py) | Python HTTP server, access checks, SQLite transactions, library and room actions, photo storage and startup options. |
| [static/app.js](static/app.js) | Plain JavaScript editor, preplay, QR links, host, TV and phone screens, polling, countdown and input handling. |
| [static/index.html](static/index.html), [static/style.css](static/style.css) | Shared shell, dialog, responsive styling and outcome cards. No build step. |
| [static/qr.js](static/qr.js), [QR-LICENSE](QR-LICENSE) | Bundled offline QR encoder and licensing. |
| [test_quiz.py](test_quiz.py), [ui_fixture.py](ui_fixture.py), [test_ui.js](test_ui.js) | Python rules and request tests, simulated session generator and Node template checks. |

`blackjack.py` is unrelated. The [README](README.md) is the host guide. Update it when the workflow changes.

## Data flow and access

All clients load the same page. The URL and credentials determine what they can do.

| View | URL shape | Access |
| --- | --- | --- |
| Editor or host controller | `/#host=<key>` or `/?room=<id>#host=<key>` | The server requires the current process key and a request from 127.0.0.1. |
| Player | `/?room=<id>` | Select a free seat and a unique nickname. The browser stores a token per room in local storage. |
| Host’s playing seat | `/?room=<id>#seat=<token>` | Private QR under **Join links**. The browser stores the seat token and clears the fragment. This grants no dashboard access. |
| TV | `/?room=<id>&tv` | Public projection. Share this window with the family. |

The server listens on all IPv4 interfaces. `--ip` changes the address in QR links only. This is plain HTTP for a trusted LAN. Anyone with the room link can claim an unused player seat. Images are served by content hash. Keep the service off the public internet.

**Protocol.** JSON requests go to `POST /api`. The client sends `op`, `room`, `key`, `token` and operation-specific data. Successful room requests return a fresh view. Validation failures return HTTP 400 with an `error` field.

- Without a room, the host uses `poll`, `save`, `upload` and `create`. Save and create check the book revision. Create accepts `practice` and an optional zero-based `only` index for single-question practice.
- Room clients use `poll`, `join`, `nickname`, `draft` and `lock`. Draft and lock send `turn` and `value`. Host controls are `start`, `simulate`, `mark`, `release` and `reveal`, all guarded by `turn`.
- `Store.request` serializes access with a process lock and runs expiry before applying the requested action. `game.public_question` and `game.view` select what the client receives. Only the authenticated host gets `upcoming`, pending marking information and private standings throughout the game. Never send the raw room or deck to players.
- The browser queues room actions, polls roughly every 650 ms and updates the countdown locally every 150 ms using server time. Preserve in-progress input across polls. Releasing a seat drops its token and nickname while retaining answers, scores and reserve.

**Persistence.** SQLite table `data(id, body)` stores JSON. The `book` row contains the editable deck, revision and saved game index. Each room ID identifies a separate session with its own deck snapshot. Editing the book affects future games only. Table `images(id, mime, data)` holds JPEG, PNG and WebP uploads by SHA-256. Questions reference `/images/<hash>`. Changing `starter()` only affects new databases. Handle missing fields in older saved decks and rooms when extending the schema. The startup code already upgrades the original placeholder names in the book.

## Game lifecycle and design decisions

The private controller receives all six `reserves` in milliseconds and computes live seconds with `reserveDisplay()`. During Steal or Share the authenticated dashboard shares seat 5 with the optional host phone. Both use the same draft and lock. The dashboard requires the host to lock before using practice autofill for these rounds.

Seat IDs are strings. Seats `"0"` through `"4"` default to Lander, Tibe, Siem, Moeders and Vaders. Tuur is seat `"5"`. The separate key `"ghost"` holds Tuur’s advance comparison score. Use seat IDs for scoring and pairing. Use `person()` to show the nickname above the smaller real name.

- **Lobby and preview.** The question index `i` starts at −1. `upcoming()` previews the next host-controlled action without changing state. Keep the prompt, image and options private until the host starts it.
- **Open.** `start()` increments `turn`, sets active seats, resets drafts and answers, and sets a server deadline in epoch milliseconds. `step` tracks phases within a multi-part question. A lock is irreversible. No pause occurs when a phone disconnects.
- **Timeout.** Each player automatically spends personal reserve after the normal deadline if enabled. The phone clock turns red and counts negative. `expire()` runs on requests, using the actual expiry instant even after a long gap. It locks the latest server-received draft. A cleared draft is blank. Without a draft the player generally scores zero.
- **Settlement.** Once all active seats finish, `settle()` applies awards, records history and moves to `between` for another round or `review` for the next question. Guess the X starts guessing automatically after a valid secret. Slides go straight to review. Only the host advances from review.
- **Visibility.** Keep phone screens simple. Hide prize amounts and cumulative scores during ordinary play. Show a lock confirmation and personal outcome. Live aggregate results can change while others answer. Wait for group settlement before announcing a group-dependent win. Leaderboard slides and the final reveal are deliberate exceptions to score privacy.
- **Final.** The host can reveal after reviewing the last entry and clearing all pending grades. The final screen includes standings and personal feedback for ranking and graded written questions.

## Question rules worth preserving

| Kind | Answer and scoring |
| --- | --- |
| `choice`, `speaker`, `exact` | Single option index, real-name seat index or exact integer. The speaker can score on their own quote. |
| `measure` | Positive target with optional unit and inclusive integer tolerance percentage. Decimal guesses use `Fraction(str(value))` for boundary checks. Every in-range player scores independently. |
| `multi` | Nonempty list of distinct zero-based option indices. Each correct pick earns 1 and each wrong pick loses 1. Unselected choices score zero. Negative totals are valid. Feedback marks each selected option and counts missed correct choices. |
| `greed` | Pick 1 through `greedMax` (default 5). The highest number tied for most frequent **repeated** pick earns zero. Every other pick earns its value times `greedMultiplier` (default 1). Legacy decks may have an unrelated `high` of 100. Five unique answers all score. |
| `average`, `closest` | Minimize absolute distance on either side of the exact mean plus offset (default −5), or a fixed target. Exclude blanks. Split ties equally and round each share to the nearest integer, halves up. |
| `pair` | Two rounds with all six seats. Pair 0–1, 2–3, 4–5, then 1–2, 3–4, 5–0. Share is 0 and Steal is 1. Show an angel or devil on lock. After round one, show only the next partner’s previous choice. Four configurable payouts allow negatives. Missing partner decision gives both zero. Tuur never enters the main standings. |
| `x` | Five rotating challengers. Even steps choose X, odd steps guess it. All four see the same independent draws from 1 through X, repeats allowed. One hit within the inclusive percentage tolerance wins the pool for all four, including a teammate who timed out. Otherwise the challenger wins. Missing X forfeits. Keep teammates’ guesses private. |
| `manual` | Written response with optional image. The host grades shuffled anonymous entries from zero to the configured maximum. Marking can wait until a break. Pending grades block ranking questions, leaderboard slides and final reveal. |
| `leader`, `rank`, `ghost` | Take a **fresh snapshot for each question** before awarding its points. Rank is one plus the number strictly ahead. All tied leaders count. After everyone finishes, disclose correctness and the relevant answer from that snapshot. |
| `slide` | Untimed announcement with optional photo. No answer controls. `showBoard` defaults to true. Hide standings again on the next ordinary question. |

**Preplay.** The editor stores Tuur’s locked answer as `prior` for questions marked `preplay`. Editing the question resets it. The eligible types are listed in Python `PREPLAY` and JavaScript `pre`. Compare everyone using only completed preplayed questions. Tuur never changes the real average, disqualified number or players’ awards. For closest guesses, a better host answer earns the full prize and a tied host earns the hypothetical extra winner’s share.

## Comeback

The per-question flag `comeback` defaults to false. At the first start of each enabled item, require pending grading to be complete and capture all lowest-scoring regular seats. Keep that selection through subrounds. Save it on the history record for deferred grading. Only the private controller receives the full list. `score_delta` doubles positive net awards for these seats when applying scores and displaying Hubris deltas. Raw awards, penalties, stake budgets and preplay comparisons retain their normal values.

## Predictions and Hubris

These are optional modes on the question being answered. Older questions without `before` behave as standard questions. The editor supports `measure`, `choice`, `multi`, `exact`, `speaker` and `manual`. Refer to [README.md](README.md) for the controls and scoring examples.

- `before` is `predict` or `bet`. At step 0, `active_question()` generates a separate decision prompt. Only the private `upcoming()` view includes the real question. Settlement stores decisions, switches to `between` and waits for another host start. Step 1 has a fresh turn, drafts and timer. It produces one history record for the whole item.
- `deck.betBudget` defaults to 20 per player for the entire session. `deck.betMax` defaults to 5 per question for new sessions. Older saved sessions without that field keep their previous rules. The server validates stakes against the lower of this cap and each seat's balance and deducts once at decision settlement. A win never restores spending capacity. The signed stake replaces normal scoring. Predictions add an exact-count bonus to ordinary scoring and do not affect host comparison.
- `score_challenge()` records correct seats separately from awards. A bonus can reward an incorrect answer and a wrong bet can carry a negative award. Written questions use saved decisions at grading time, even if the host has advanced. Only personal decision feedback and the aggregate prediction count are public to the relevant clients.

## Continuing development

For a new question type, start with `multi` for ordinary scoring or `x` for multi-step play.

1. Update Python defaults, kind registration, `validate`, `valid`, `options` and `simulate`. Choose an answer representation that round-trips through JSON and SQLite.
2. Implement scoring in `ordinary` or the special phase logic in `start` and `settle`. Check preview, timeouts, blank answers, ties and preplay. Expose only necessary fields in `public_question` and `view`.
3. Update the JavaScript kind list, editor rules, save handling, preview, player inputs, results, host and TV views. Escape user text with `esc()`. Keep Python and JavaScript option indices aligned.
4. Add rule and privacy tests, then exercise the type in the UI fixture. Use a disposable database for interactive testing.

### Verification at handoff

```sh
python3 -m unittest -v
node --check static/app.js
python3 ui_fixture.py | node test_ui.js
```

All 32 Python tests passed, JavaScript syntax checked successfully, and the host, phone and TV templates each passed 55 simulated states. Node is only needed for development checks. The HTTP tests use a fake socket and the template tests use a minimal DOM stub.

**Next useful check** is a rehearsal on real iPhone Safari and Android Chrome over the home Wi-Fi. The development sandbox blocked network sockets and a live Firefox run. Verify QR joining, nickname entry, touch selection and draft recovery, image sizing, timer behaviour after screen lock, both neighbour rounds, the TV privacy boundary and saved-session recovery. No real-device result is recorded here.

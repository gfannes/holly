# Holly · Family Christmas Quiz

From this directory, run the following command using Python 3.10 or newer.

```sh
python3 quiz.py
```

Open the **private host link** printed in the terminal on that same laptop. Keep the terminal running. The app uses Python's standard library and local browser assets. There are no packages or accounts to set up.

## Try it alone

Choose **Practice** and click **Show question & start timer**. Use **Open player tab** to try one seat, then **Fill remaining seats** to simulate other answers. You can also simulate everyone. Each click fills one answering phase, including the secret and guessing phases of Guess the X. Use **Preview → Practice this question** in the editor for an isolated test. Each practice session has its own scores, reserves and saved state. Ranking questions in isolation start with everyone tied.

## Prepare the quiz

1. In **Seats & timing**, enter five names clockwise around the table with yourself in the last seat. The first seats pair up as 1–2, 3–4 and 5–host. The second round uses 2–3, 4–5 and host–1.
2. Edit the sample questions. Replace the sample family quote and select its speaker. Add your own picture to the Dutch handwriting question. JPEG, PNG and WebP files up to about 11 MB work. Tap a photo on a phone to open it for closer inspection. Use the arrows to reorder questions.
3. Set the time, points and rules before creating a session. The defaults are examples for testing. Editing the deck only affects future sessions. Each ranking question uses the standings when you start it. After everyone finishes, each player sees whether their guess was correct and the answer at that moment. Tied leaders all count.
4. Under **Play in advance**, lock a guess for each selected question. Saving an edit to a question resets its preplay answer. A live host-ranking question needs at least one earlier preplayed question. To skip preplay, uncheck it in each selected question and remove the host-ranking question.

## Multiple answers

Choose **Add question → Select multiple answers**. Enter each choice and tick the correct ones. Players can select any number of choices and change their picks until they lock. Each correct pick earns one point and each wrong pick loses one, including below zero. Unselected options score zero. A blank timeout also scores zero. The result marks each pick and gives the number of missed correct choices.

## Round announcements

Use **Add question → Round announcement** to insert a break between rounds. Enter your message and optionally upload a photo. Leave **Show leaderboard with scores** checked to display current standings on phones and TV. Clear it for a message alone. Finish any outstanding grading before displaying scores. The announcement has no input or countdown and stays visible until you advance. The next question hides the leaderboard again.

## Play together

- Put the laptop and phones on the same trusted Wi-Fi. Allow the laptop's firewall to accept local connections to TCP port 8765. Guest networks may block connections between devices. If your QR code points to a VPN or loopback address, restart with the laptop's Wi-Fi address, for example `python3 quiz.py --ip 192.168.1.23`. Use `--port 8766` if needed.
- Select **Start live quiz**. Share only the **TV view** window on the television. Players scan its QR code or type the room URL, select their real name and choose a unique nickname. Real names appear below nicknames. The host dashboard shows scores, so keep it private.
- On the dashboard open **Join links** and expand **Private host seat**. Scan this second code on your own phone and choose your nickname for Steal or Share. The code only joins the sixth seat. Your dashboard stays on the laptop.
- Read the **Private preview** on the laptop and explain the rules at your own pace. Only **Show question & start timer** sends the question to phones and TV and starts the clock. Each question closes when all active players lock or run out of time. You control when the next question or duel starts. The four guesses begin automatically when the challenger locks X.
- Use **Mark answers** to award points to anonymous written guesses before the next standings question or final reveal. Each submission can be marked once. Select **Reveal final standings** to share totals.
- To reconnect, reopen the same room in the same browser. For a replacement phone, use **Release** on the host screen and have the player select their seat again. Time continues while disconnected. Only drafts received by the server before the deadline can be counted.
- Stop with Ctrl+C. To resume, run the command again, open the newly printed host link, and select the session under **Saved sessions**. The private file `quiz.sqlite3` stores the deck, photos, preplay answers and sessions. Back it up with the app stopped. Use `--db another.sqlite3` for a separate quiz.

## Scoring conventions

- Greed disqualifies the highest number among the most frequent repeated choices. Unique choices always earn their number.
- Closest guesses split the prize, rounded to the nearest whole point with halves up. The average uses valid locked entries and full precision. The live display rounds to two decimals.
- Host comparison uses only preplayed questions completed before that ranking question. The host is judged against the players' actual target and losing Greed number. A closer host guess earns the full prize. A tie earns the hypothetical additional winner's share. The five real awards never change. Rank is one plus the number of people strictly ahead.
- Steal or Share reveals only the next partner's previous decision after the first round ends. A missing decision gives that pair zero.
- Guess the X draws independently from 1 through X, including repeats. One guess within the inclusive tolerance wins for all four. They split the group pool equally, even if a teammate missed the deadline. A missing X forfeits the duel. Guesses stay private.
- Timers use the server clock. Overtime automatically spends the player's remaining bank. The last valid current draft is locked on timeout. A cleared or invalid entry counts as blank.

This is a trusted home-network app. It uses plain HTTP, and anyone with the room link can claim an unoccupied seat. Do not expose the port to the internet.

## Checks

```sh
python3 -m unittest -v
node --check static/app.js
python3 ui_fixture.py | node test_ui.js
```

Node is only used for template smoke tests. The offline QR encoder in `static/qr.js` bundles the QRCode modules from qrcode-terminal with a browser loader. See `QR-LICENSE`.

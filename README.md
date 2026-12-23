# Early Tells

A VALORANT prep tool for one question: what does this opponent do in the first seconds of a round that gives away the site?

Pick an opponent and a map. You get the ability casts that point to one site, how often each one was right in matches it was not found in, and every round behind it to replay on the map. There is also a practice mode: watch the opening of a real round, call the site, then see where they went.

Built for Cloud9 x JetBrains: Sky's The Limit 2026, Category 1.

**[Watch the demo (1:49)](https://youtu.be/87FyZzGYjxg)**

![A prep sheet for one opponent on one map](docs/prep-sheet.jpg)

## Run it

You need Python 3.12 or newer and the official match data. The data is not in this repository and must not be added to it.

```bash
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
git clone https://github.com/jskinner-bizai/early-tells.git
cd early-tells
python -m venv .venv
.venv/Scripts/activate        # macOS and Linux: source .venv/bin/activate
pip install orjson zstandard
python -m earlytells
```

The two folders should sit next to each other. If the data is somewhere else, set `STL_DATA_DIR`. The first run reads all 857 series, which takes a few minutes, and keeps the result in `cache/`. Later runs start in seconds. The server only listens on your own computer.

The home page also lists what your own team gives away. That is Cloud9 unless you pass `--us "Another Team"`.

`python -m earlytells --check` prints the scorecard for every team without opening the app.

## How a tell is found and checked

1. Take one team attacking on one map and put its series in date order. The first 60% are the older matches, the rest are the newer ones.
2. In the older matches, look at every ability cast from every callout in the first 10, 15 or 20 seconds. Keep it as a tell if it came up in 8 or more planted rounds, at least 65% of those went to one site, and a team with no tell would show that less than 5% of the time.
3. Grade it on the newer matches only. "Held up" means it was right more than half the time and better than the team's usual rate for that site. Under five newer rounds is "not proven yet".

Rounds where the bomb goes down within five seconds of the window are left out, because by then there is nothing left to read.

## Does it work?

Across every team, with a 15 second window:

| | |
|---|---|
| Tells found | 96 |
| Right in the older matches, where they were found | 81% |
| Right in newer matches | 282 of 472 rounds, 60% |
| What each team's usual site rate would get | 45% |
| Always guessing each team's favorite site, same rounds | 41% |

The drop from 81% to 60% is the point of the second check. A tool that only showed the first number would be selling luck.

## What it can't tell you

- Only rounds with a plant are counted. An attack that dies on the way in has no site in the data.
- We are looking at many casts per team, so some tells are luck. That is why the newer matches decide, and why small counts are always on screen.
- Only 215 of 1,094 team and map pairs have enough rounds to judge. The app says so rather than guessing.
- It shows where an ability was cast from, not where it landed.
- Teams change players and plans. Check the dates.

## How PyCharm was used

The first draft was written outside the IDE. It then moved into PyCharm 2026.3, where the project was opened, corrected and extended:

- PyCharm's inspections flagged places where the code didn't rule out a round with no known site, and a method that didn't match the class it came from. Both were fixed there.
- Files were created and changed through PyCharm's built-in MCP server, with the project's interpreter and tests set up in the IDE.
- The "What are we giving away?" view was added and checked in PyCharm.

The `.idea` folder is included.

## Tests

```bash
pip install pytest
pytest
```

The tests build a small made-up data set in the same format. No match data is used or stored.

## Credits

Match data is provided by GRID and Cloud9 for the hackathon. Callout names and coordinates come from [valorant-api.com](https://valorant-api.com). Barlow is used under the SIL Open Font License. VALORANT is a trademark of Riot Games. This project is not endorsed by Riot Games, GRID or Cloud9.

Code is under the MIT licence.

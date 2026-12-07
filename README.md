# Broncos Seeding Tracker

A weekly "who to root for" report for the Denver Broncos. Give it an AFC standings snapshot and the week's remaining schedule, and it shows Denver's current AFC seed plus, for each game that does not involve Denver, which team to root for and why.

Built with Grok Bot.

The files in `examples/` are **example data** for a demo report. They are not official or live NFL standings or the official schedule.

## What it does

- Computes the Broncos' current AFC seed from the standings snapshot.
- Shows Denver's place in the AFC West and how many games they sit behind the division leader.
- For each remaining game that does not involve Denver, names the result that best helps Denver's division or wild-card seed.
- Skips Denver's own game (win that one yourself).
- Says "No preference" when a game does not change Denver's seed or a close race.

## How it works

Seeding follows the NFL's basic structure: the four AFC division winners are seeds 1-4, then the next three teams are wild cards (seeds 5-7). A wild-card team cannot jump a division winner, even with the same record.

Tiebreaks used here are a **simple approximation**:

1. Winning percentage (a tie counts as half a win)
2. Conference record
3. Division record

Official NFL tiebreakers are more complex (head-to-head, common games, strength of victory, and more) and may produce a different order when records are tied.

Each game is scored on its own, with no other results changed. The tool prefers the outcome that gives Denver the better AFC seed. If the seed is the same either way, it then prefers the outcome that improves Denver's AFC West place or trims the deficit to the division leader. If that is also unchanged, it roots against a close competitor (an AFC West rival, or a wild-card team within two games of Denver) and otherwise reports no preference. Other divisions' current division leaders are not treated as wild-card threats.

## How to run it

Python 3.10 or later. Standard library only; no packages to install.

```bash
python3 tracker.py \
  --standings examples/standings.json \
  --schedule examples/schedule.json
```

Run the tests:

```bash
python3 tests.py
```

## Example output

The command above prints this report from the example files (sample data, not live NFL standings):

```
Broncos Seeding Tracker
Week 14  (as of 2026-12-07)

Current AFC seed: #6 (Wild Card)
AFC West: 2nd place, 1 game behind the division leader, 9-4 (Denver Broncos)

Who to root for this week
-------------------------

Kansas City Chiefs (KC) at Houston Texans (HOU)
  Root for: Houston Texans (HOU)
  Why: A HOU win trims Denver's deficit in the AFC West (from 1 game to 0.5 games behind the leader).

New England Patriots (NE) at Los Angeles Chargers (LAC)
  Root for: Los Angeles Chargers (LAC)
  Why: A LAC win moves Denver from #6 (Wild Card) to #5 (Wild Card) in this one-game snapshot.

Cincinnati Bengals (CIN) at Pittsburgh Steelers (PIT)
  Root for: Cincinnati Bengals (CIN)
  Why: Denver's seed stays #6 (Wild Card) either way. A CIN win keeps PIT from gaining ground as a competitor.

Buffalo Bills (BUF) at Miami Dolphins (MIA)
  Root for: No preference
  Why: Denver's seed stays #6 (Wild Card) either way, and this game does not change the AFC West race in this snapshot.

Indianapolis Colts (IND) at Jacksonville Jaguars (JAX)
  Root for: Jacksonville Jaguars (JAX)
  Why: Denver's seed stays #6 (Wild Card) either way. A JAX win keeps IND from gaining ground as a competitor.

Las Vegas Raiders (LV) at Tennessee Titans (TEN)
  Root for: No preference
  Why: Denver's seed stays #6 (Wild Card) either way, and this game does not change the AFC West race in this snapshot.

Baltimore Ravens (BAL) at Seattle Seahawks (SEA)
  Root for: No preference
  Why: Denver's seed stays #6 (Wild Card) either way, and this game does not change the AFC West race in this snapshot.

Denver Broncos (DEN) at Cleveland Browns (CLE)
  Denver is playing Cleveland Browns (CLE). Win this one — not a rooting suggestion.

Note: Seeds use win-loss-tie records with a simple tiebreak (winning percentage, then conference record, then division record). Official NFL tiebreakers are more complex (head-to-head, common games, strength of victory, and more) and may differ. Each game is scored on its own, with no other results changed.
```

Replace `examples/standings.json` and `examples/schedule.json` with a real weekly snapshot when you run it for an actual week.

## License

MIT

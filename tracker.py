#!/usr/bin/env python3
"""Weekly Denver Broncos AFC seeding and who-to-root-for report.

Given an AFC standings snapshot and the week's remaining schedule, this
tool shows Denver's current AFC seed and, for each game that does not
involve Denver, which team to root for and why.

Seeding follows the NFL's basic structure (division winners are seeds
1-4, then three wild cards). Tiebreaks used here are a simple
approximation: winning percentage, then conference record, then division
record. Official NFL tiebreakers are more complex (head-to-head, common
games, strength of victory, and more) and may differ.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, replace
from pathlib import Path

BRONCOS_ABBR = "DEN"
CONFERENCE = "AFC"

# Used only for labels when a team is not in the standings file (for example an NFC opponent).
TEAM_NAMES = {
    "ARI": "Arizona Cardinals",
    "ATL": "Atlanta Falcons",
    "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills",
    "CAR": "Carolina Panthers",
    "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals",
    "CLE": "Cleveland Browns",
    "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos",
    "DET": "Detroit Lions",
    "GB": "Green Bay Packers",
    "HOU": "Houston Texans",
    "IND": "Indianapolis Colts",
    "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs",
    "LAC": "Los Angeles Chargers",
    "LAR": "Los Angeles Rams",
    "LV": "Las Vegas Raiders",
    "MIA": "Miami Dolphins",
    "MIN": "Minnesota Vikings",
    "NE": "New England Patriots",
    "NO": "New Orleans Saints",
    "NYG": "New York Giants",
    "NYJ": "New York Jets",
    "PHI": "Philadelphia Eagles",
    "PIT": "Pittsburgh Steelers",
    "SEA": "Seattle Seahawks",
    "SF": "San Francisco 49ers",
    "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans",
    "WAS": "Washington Commanders",
}



@dataclass(frozen=True)
class Team:
    name: str
    abbr: str
    conference: str
    division: str
    wins: int
    losses: int
    ties: int = 0
    conference_wins: int = 0
    conference_losses: int = 0
    conference_ties: int = 0
    division_wins: int = 0
    division_losses: int = 0
    division_ties: int = 0

    @property
    def games(self) -> int:
        return self.wins + self.losses + self.ties

    @property
    def win_pct(self) -> float:
        if self.games == 0:
            return 0.0
        return (self.wins + 0.5 * self.ties) / self.games

    @property
    def conference_games(self) -> int:
        return self.conference_wins + self.conference_losses + self.conference_ties

    @property
    def conference_pct(self) -> float:
        if self.conference_games == 0:
            return 0.0
        return (self.conference_wins + 0.5 * self.conference_ties) / self.conference_games

    @property
    def division_games(self) -> int:
        return self.division_wins + self.division_losses + self.division_ties

    @property
    def division_pct(self) -> float:
        if self.division_games == 0:
            return 0.0
        return (self.division_wins + 0.5 * self.division_ties) / self.division_games

    @property
    def record(self) -> str:
        if self.ties:
            return f"{self.wins}-{self.losses}-{self.ties}"
        return f"{self.wins}-{self.losses}"

    def sort_key(self) -> tuple:
        """Simple tiebreak approximation, not official NFL tiebreakers."""
        return (self.win_pct, self.conference_pct, self.division_pct)

    def apply_result(self, won: bool, *, vs: "Team") -> "Team":
        same_conference = self.conference == vs.conference
        same_division = same_conference and self.division == vs.division
        if won:
            return replace(
                self,
                wins=self.wins + 1,
                conference_wins=self.conference_wins + (1 if same_conference else 0),
                division_wins=self.division_wins + (1 if same_division else 0),
            )
        return replace(
            self,
            losses=self.losses + 1,
            conference_losses=self.conference_losses + (1 if same_conference else 0),
            division_losses=self.division_losses + (1 if same_division else 0),
        )


@dataclass(frozen=True)
class Game:
    away: str
    home: str


@dataclass(frozen=True)
class SeededTeam:
    team: Team
    seed: int | None
    role: str
    division_place: int
    games_behind_leader: float


class DataError(ValueError):
    """Standings or schedule data is invalid."""


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_standings(path: Path) -> tuple[str, int | None, dict[str, Team]]:
    data = load_json(path)
    if not isinstance(data, dict) or "teams" not in data:
        raise DataError(f"{path} must be an object with a 'teams' list.")
    as_of = str(data.get("as_of") or "unknown date")
    week = data.get("week")
    teams: dict[str, Team] = {}
    for row in data["teams"]:
        team = Team(
            name=str(row["name"]),
            abbr=str(row["abbr"]).upper().strip(),
            conference=str(row["conference"]).upper().strip(),
            division=str(row["division"]).strip(),
            wins=int(row["wins"]),
            losses=int(row["losses"]),
            ties=int(row.get("ties") or 0),
            conference_wins=int(row.get("conference_wins") or 0),
            conference_losses=int(row.get("conference_losses") or 0),
            conference_ties=int(row.get("conference_ties") or 0),
            division_wins=int(row.get("division_wins") or 0),
            division_losses=int(row.get("division_losses") or 0),
            division_ties=int(row.get("division_ties") or 0),
        )
        teams[team.abbr] = team
    if BRONCOS_ABBR not in teams:
        raise DataError("Standings must include the Denver Broncos (abbr DEN).")
    return as_of, (int(week) if week is not None else None), teams


def load_schedule(path: Path) -> tuple[int | None, list[Game]]:
    data = load_json(path)
    if not isinstance(data, dict) or "games" not in data:
        raise DataError(f"{path} must be an object with a 'games' list.")
    week = data.get("week")
    games = [
        Game(away=str(row["away"]).upper().strip(), home=str(row["home"]).upper().strip())
        for row in data["games"]
    ]
    return (int(week) if week is not None else None), games


def games_behind(leader: Team, team: Team) -> float:
    """Games behind, counting a tie as a half game."""
    return ((leader.wins - team.wins) + (team.losses - leader.losses)) / 2


def division_places(teams: list[Team]) -> dict[str, tuple[int, float]]:
    """Map abbr -> (place in its division, games behind that division's leader)."""
    result: dict[str, tuple[int, float]] = {}
    by_div: dict[tuple[str, str], list[Team]] = {}
    for team in teams:
        by_div.setdefault((team.conference, team.division), []).append(team)
    for group in by_div.values():
        ordered = sorted(group, key=lambda team: team.sort_key(), reverse=True)
        leader = ordered[0]
        last_key = None
        last_place = 0
        for index, team in enumerate(ordered, start=1):
            key = team.sort_key()
            place = last_place if last_key == key else index
            last_key = key
            last_place = place
            result[team.abbr] = (place, games_behind(leader, team))
        # Recompute games behind after ties so everyone is vs the leader
        for team in ordered:
            place, _ = result[team.abbr]
            result[team.abbr] = (place, games_behind(leader, team))
    return result


def afc_teams(teams: dict[str, Team]) -> list[Team]:
    return [team for team in teams.values() if team.conference == CONFERENCE]


def seed_afc(teams: dict[str, Team]) -> dict[str, SeededTeam]:
    """Assign AFC seeds 1-7 with a simple record-based approximation.

    Division winners take seeds 1-4, ordered by the tiebreak approximation.
    The next three teams are wild cards, seeds 5-7. Remaining AFC teams
    are unseeded. Official NFL tiebreakers may produce a different order
    when records are tied.
    """
    conference = afc_teams(teams)
    places = division_places(conference)
    winners: list[Team] = []
    rest: list[Team] = []
    for team in conference:
        if places[team.abbr][0] == 1:
            winners.append(team)
        else:
            rest.append(team)
    winners_sorted = sorted(winners, key=lambda team: team.sort_key(), reverse=True)
    rest_sorted = sorted(rest, key=lambda team: team.sort_key(), reverse=True)

    seeded: dict[str, SeededTeam] = {}

    def assign(ordered: list[Team], start: int, role: str, limit: int | None = None) -> None:
        last_key = None
        last_seed = 0
        assigned = 0
        for index, team in enumerate(ordered):
            if limit is not None and assigned >= limit:
                place, behind = places[team.abbr]
                seeded[team.abbr] = SeededTeam(team, None, "out", place, behind)
                continue
            key = team.sort_key()
            seed = last_seed if last_key == key else start + index
            last_key = key
            last_seed = seed
            place, behind = places[team.abbr]
            seeded[team.abbr] = SeededTeam(team, seed, role, place, behind)
            assigned += 1

    assign(winners_sorted, 1, "division")
    assign(rest_sorted, 5, "wild card", limit=3)
    return seeded


def apply_game(teams: dict[str, Team], winner_abbr: str, loser_abbr: str) -> dict[str, Team]:
    updated = dict(teams)
    winner = updated.get(winner_abbr)
    loser = updated.get(loser_abbr)
    if winner is None or loser is None:
        # Opponent may be NFC and absent from the AFC standings file.
        if winner is not None and loser is None:
            vs = Team(
                name=loser_abbr,
                abbr=loser_abbr,
                conference="NFC",
                division="",
                wins=0,
                losses=0,
            )
            updated[winner_abbr] = winner.apply_result(True, vs=vs)
        elif loser is not None and winner is None:
            vs = Team(
                name=winner_abbr,
                abbr=winner_abbr,
                conference="NFC",
                division="",
                wins=0,
                losses=0,
            )
            updated[loser_abbr] = loser.apply_result(False, vs=vs)
        return updated
    updated[winner_abbr] = winner.apply_result(True, vs=loser)
    updated[loser_abbr] = loser.apply_result(False, vs=winner)
    return updated


def denver_outlook(teams: dict[str, Team]) -> SeededTeam:
    seeded = seed_afc(teams)
    if BRONCOS_ABBR not in seeded:
        raise DataError("Could not seed the Denver Broncos. Check that DEN is in the AFC.")
    return seeded[BRONCOS_ABBR]


def better_for_denver(left: SeededTeam, right: SeededTeam) -> int:
    """Return 1 if left is better for Denver, -1 if right is better, 0 if equal.

    Priority: better (lower) AFC seed, then better division place, then
    fewer games behind the division leader.
    """
    def key(outlook: SeededTeam) -> tuple:
        seed = outlook.seed if outlook.seed is not None else 99
        return (-seed, -outlook.division_place, -outlook.games_behind_leader)

    # Larger is better after the sign flip above? We want lower seed better.
    # key uses negative so max is better... wait I used negative then compare.
    left_key = (
        outlook_seed_value(left),
        left.division_place,
        left.games_behind_leader,
    )
    right_key = (
        outlook_seed_value(right),
        right.division_place,
        right.games_behind_leader,
    )
    if left_key < right_key:
        return 1
    if left_key > right_key:
        return -1
    return 0


def outlook_seed_value(outlook: SeededTeam) -> int:
    return outlook.seed if outlook.seed is not None else 99


def team_label(teams: dict[str, Team], abbr: str) -> str:
    team = teams.get(abbr)
    if team is not None:
        return f"{team.name} ({abbr})"
    name = TEAM_NAMES.get(abbr)
    if name:
        return f"{name} ({abbr})"
    return abbr


def article_for(abbr: str) -> str:
    return "An" if abbr[:1] in {"A", "E", "I", "O", "U"} else "A"


def explain_choice(
    game: Game,
    root_for: str,
    away_outlook: SeededTeam,
    home_outlook: SeededTeam,
    baseline: SeededTeam,
    teams: dict[str, Team],
) -> str:
    other = game.home if root_for == game.away else game.away
    comparison = better_for_denver(away_outlook, home_outlook)
    if comparison != 0:
        winner_outlook = away_outlook if root_for == game.away else home_outlook
        seed_now = format_seed(baseline)
        seed_then = format_seed(winner_outlook)
        if winner_outlook.seed != baseline.seed:
            return (
                f"{article_for(root_for)} {root_for} win moves Denver from {seed_now} to {seed_then} "
                "in this one-game snapshot."
            )
        if winner_outlook.division_place < baseline.division_place:
            return (
                f"{article_for(root_for)} {root_for} win improves Denver's place in the AFC West "
                f"(from {ordinal(baseline.division_place)} to "
                f"{ordinal(winner_outlook.division_place)} in this snapshot)."
            )
        if winner_outlook.games_behind_leader + 1e-9 < baseline.games_behind_leader:
            return (
                f"{article_for(root_for)} {root_for} win trims Denver's deficit in the AFC West "
                f"(from {format_gb(baseline.games_behind_leader)} to "
                f"{format_gb(winner_outlook.games_behind_leader)} behind the leader)."
            )
        return f"{article_for(root_for)} {root_for} win is the better result for Denver's seed or division race."
    # Seed and division outlook tied: root against the closer threat if one side is AFC.
    threat = closer_threat(teams, game.away, game.home, baseline)
    if threat and threat == other:
        return (
            f"Denver's seed stays {format_seed(baseline)} either way. "
            f"{article_for(root_for)} {root_for} win keeps {threat} from gaining ground as a competitor."
        )
    return (
        f"Denver's seed stays {format_seed(baseline)} either way, and this game "
        "does not change the AFC West race in this snapshot."
    )


def closer_threat(teams: dict[str, Team], away: str, home: str, baseline: SeededTeam) -> str | None:
    """Return the more relevant AFC competitor in the game, if any.

    A team counts when a loss actually helps Denver: a close AFC West rival,
    or a wild-card team within two games of Denver. Other divisions' current
    division leaders are skipped; they already hold a 1-4 slot, and this
    branch only runs when Denver's seed does not change either way.
    """
    seeded = seed_afc(teams)
    scored: list[tuple[tuple, str]] = []
    for abbr in (away, home):
        team = teams.get(abbr)
        if team is None or team.conference != CONFERENCE or abbr == BRONCOS_ABBR:
            continue
        outlook = seeded.get(abbr)
        behind_denver = games_behind(baseline.team, team)
        same_division = team.division == baseline.team.division
        if same_division:
            # Ignore division mates that are already well behind Denver.
            if behind_denver > 2 + 1e-9:
                continue
        else:
            if outlook is not None and outlook.role == "division":
                continue
            if behind_denver > 2 + 1e-9:
                continue
        gap = abs(team.win_pct - baseline.team.win_pct)
        scored.append(((0 if same_division else 1, gap, -team.win_pct), abbr))
    if not scored:
        return None
    scored.sort()
    return scored[0][1]


def format_seed(outlook: SeededTeam) -> str:
    if outlook.seed is None:
        return "outside the top 7"
    role = "Division winner" if outlook.role == "division" else "Wild Card"
    return f"#{outlook.seed} ({role})"


def format_gb(value: float) -> str:
    if abs(value) < 1e-9:
        return "0 games"
    if abs(value - int(value)) < 1e-9:
        n = int(value)
        return f"{n} game" if n == 1 else f"{n} games"
    return f"{value:g} games"


def ordinal(value: int) -> str:
    if 10 <= value % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")
    return f"{value}{suffix}"


def analyze_game(game: Game, teams: dict[str, Team], baseline: SeededTeam) -> tuple[str, str, str] | str:
    """Return (root_for_abbr, root_for_label, why) or a skip message string."""
    participants = {game.away, game.home}
    if BRONCOS_ABBR in participants:
        opponent = game.home if game.away == BRONCOS_ABBR else game.away
        return f"Denver is playing {team_label(teams, opponent)}. Win this one — not a rooting suggestion."

    away_teams = apply_game(teams, game.away, game.home)
    home_teams = apply_game(teams, game.home, game.away)
    away_outlook = denver_outlook(away_teams)
    home_outlook = denver_outlook(home_teams)
    comparison = better_for_denver(away_outlook, home_outlook)
    if comparison > 0:
        root_for = game.away
    elif comparison < 0:
        root_for = game.home
    else:
        threat = closer_threat(teams, game.away, game.home, baseline)
        if threat == game.away:
            root_for = game.home
        elif threat == game.home:
            root_for = game.away
        else:
            why = explain_choice(game, game.away, away_outlook, home_outlook, baseline, teams)
            return (
                "Either",
                "No preference",
                why,
            )
    why = explain_choice(game, root_for, away_outlook, home_outlook, baseline, teams)
    return root_for, team_label(teams, root_for), why


def build_report(
    as_of: str,
    week: int | None,
    teams: dict[str, Team],
    games: list[Game],
) -> str:
    baseline = denver_outlook(teams)
    week_label = f"Week {week}" if week is not None else "This week"
    lines = [
        "Broncos Seeding Tracker",
        f"{week_label}  (as of {as_of})",
        "",
        f"Current AFC seed: {format_seed(baseline)}",
        (
            f"AFC West: {ordinal(baseline.division_place)} place, "
            f"{format_gb(baseline.games_behind_leader)} behind the division leader, "
            f"{baseline.team.record} ({baseline.team.name})"
        ),
        "",
        "Who to root for this week",
        "-------------------------",
    ]

    for game in games:
        heading = f"{team_label(teams, game.away)} at {team_label(teams, game.home)}"
        lines.append("")
        lines.append(heading)
        result = analyze_game(game, teams, baseline)
        if isinstance(result, str):
            lines.append(f"  {result}")
            continue
        _abbr, label, why = result
        lines.append(f"  Root for: {label}")
        lines.append(f"  Why: {why}")

    lines.append("")
    lines.append(
        "Note: Seeds use win-loss-tie records with a simple tiebreak "
        "(winning percentage, then conference record, then division record). "
        "Official NFL tiebreakers are more complex (head-to-head, common games, "
        "strength of victory, and more) and may differ. Each game is scored "
        "on its own, with no other results changed."
    )
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Show the Denver Broncos' AFC seed and who to root for in this "
            "week's other games."
        )
    )
    parser.add_argument("--standings", required=True, type=Path, help="JSON AFC standings snapshot.")
    parser.add_argument("--schedule", required=True, type=Path, help="JSON list of this week's games.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        as_of, standings_week, teams = load_standings(args.standings)
        schedule_week, games = load_schedule(args.schedule)
        week = schedule_week if schedule_week is not None else standings_week
    except (OSError, json.JSONDecodeError, DataError, KeyError, TypeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(build_report(as_of, week, teams, games))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

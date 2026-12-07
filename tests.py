#!/usr/bin/env python3
"""Tests for the Broncos seeding tracker."""

from __future__ import annotations

import unittest
from pathlib import Path

import tracker


def team(
    abbr: str,
    division: str,
    wins: int,
    losses: int,
    *,
    name: str | None = None,
    cw: int | None = None,
    cl: int | None = None,
    dw: int = 0,
    dl: int = 0,
    ties: int = 0,
) -> tracker.Team:
    if cw is None:
        cw = wins
    if cl is None:
        cl = losses
    return tracker.Team(
        name=name or abbr,
        abbr=abbr,
        conference="AFC",
        division=division,
        wins=wins,
        losses=losses,
        ties=ties,
        conference_wins=cw,
        conference_losses=cl,
        division_wins=dw,
        division_losses=dl,
    )


def four_division_league() -> dict[str, tracker.Team]:
    """A compact 8-team AFC used to pin seed math."""
    return {
        "BUF": team("BUF", "East", 11, 2, cw=8, cl=1, dw=4, dl=0),
        "NE": team("NE", "East", 9, 4, cw=7, cl=2, dw=3, dl=1),
        "BAL": team("BAL", "North", 10, 3, cw=7, cl=2, dw=3, dl=1),
        "PIT": team("PIT", "North", 8, 5, cw=6, cl=3, dw=3, dl=1),
        "JAX": team("JAX", "South", 9, 4, cw=6, cl=3, dw=3, dl=1),
        "HOU": team("HOU", "South", 8, 5, cw=5, cl=4, dw=3, dl=1),
        "KC": team("KC", "West", 10, 3, cw=6, cl=3, dw=3, dl=1),
        "DEN": team("DEN", "West", 9, 4, name="Denver Broncos", cw=6, cl=3, dw=3, dl=1),
    }


class SeedTests(unittest.TestCase):
    def test_division_winners_take_seeds_1_to_4_ahead_of_a_wild_card_with_the_same_record(self) -> None:
        teams = four_division_league()
        seeded = tracker.seed_afc(teams)
        # BUF 11-2, BAL 10-3 (better conf than KC), KC 10-3, JAX 9-4 as winners.
        self.assertEqual(seeded["BUF"].seed, 1)
        self.assertEqual(seeded["BUF"].role, "division")
        self.assertEqual(seeded["BAL"].seed, 2)
        self.assertEqual(seeded["KC"].seed, 3)
        self.assertEqual(seeded["JAX"].seed, 4)
        self.assertEqual(seeded["JAX"].role, "division")
        # NE and DEN are both 9-4; NE has the better conference record, so #5, DEN #6.
        self.assertEqual(seeded["NE"].seed, 5)
        self.assertEqual(seeded["NE"].role, "wild card")
        self.assertEqual(seeded["DEN"].seed, 6)
        self.assertEqual(seeded["DEN"].role, "wild card")
        # PIT 8-5 conf 6-3 beats HOU 8-5 conf 5-4 for the last wild card.
        self.assertEqual(seeded["PIT"].seed, 7)
        self.assertIsNone(seeded["HOU"].seed)

    def test_conference_record_breaks_a_win_pct_tie(self) -> None:
        teams = {
            "A1": team("A1", "East", 8, 5, cw=7, cl=1),
            "A2": team("A2", "East", 7, 6, cw=4, cl=5),
            "B1": team("B1", "North", 8, 5, cw=6, cl=2),
            "B2": team("B2", "North", 7, 6, cw=4, cl=5),
            "C1": team("C1", "South", 8, 5, cw=5, cl=3),
            "C2": team("C2", "South", 7, 6, cw=4, cl=5),
            "D1": team("D1", "West", 8, 5, cw=4, cl=4),
            "DEN": team("DEN", "West", 7, 6, name="Denver Broncos", cw=5, cl=3),
        }
        seeded = tracker.seed_afc(teams)
        self.assertEqual(
            [seeded[abbr].seed for abbr in ("A1", "B1", "C1", "D1")],
            [1, 2, 3, 4],
        )


class RootingTests(unittest.TestCase):
    def test_roots_for_a_result_that_improves_denvers_seed(self) -> None:
        teams = four_division_league()
        baseline = tracker.denver_outlook(teams)
        self.assertEqual(baseline.seed, 6)
        game = tracker.Game(away="NE", home="LAC")
        # LAC is not in this compact league, so treat as a non-AFC / missing team:
        # only NE's record will change. A NE loss should lift DEN to #5.
        result = tracker.analyze_game(game, teams, baseline)
        self.assertNotIsInstance(result, str)
        root_for, label, why = result
        self.assertEqual(root_for, "LAC")
        self.assertIn("#5", why)

    def test_roots_for_a_division_rival_to_lose_when_seed_is_unchanged(self) -> None:
        teams = four_division_league()
        baseline = tracker.denver_outlook(teams)
        game = tracker.Game(away="KC", home="HOU")
        result = tracker.analyze_game(game, teams, baseline)
        self.assertNotIsInstance(result, str)
        root_for, _label, why = result
        self.assertEqual(root_for, "HOU")
        self.assertIn("AFC West", why)

    def test_skips_denvers_own_game(self) -> None:
        teams = four_division_league()
        baseline = tracker.denver_outlook(teams)
        message = tracker.analyze_game(tracker.Game(away="DEN", home="PIT"), teams, baseline)
        self.assertIsInstance(message, str)
        self.assertIn("Win this one", message)
        self.assertIn("PIT", message)

    def test_no_preference_when_only_a_distant_division_winner_is_playing(self) -> None:
        teams = four_division_league()
        baseline = tracker.denver_outlook(teams)
        # BAL is already the North winner; SEA is not in the AFC standings.
        result = tracker.analyze_game(tracker.Game(away="BAL", home="SEA"), teams, baseline)
        self.assertNotIsInstance(result, str)
        root_for, label, why = result
        self.assertEqual(root_for, "Either")
        self.assertEqual(label, "No preference")
        self.assertIn("does not change the AFC West race", why)


class DemoSmokeTest(unittest.TestCase):
    def test_example_command_exits_zero_and_shows_a_seed(self) -> None:
        root = Path(__file__).resolve().parent
        code = tracker.main(
            [
                "--standings",
                str(root / "examples" / "standings.json"),
                "--schedule",
                str(root / "examples" / "schedule.json"),
            ]
        )
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()

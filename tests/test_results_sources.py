import os
import sys
import unittest
from datetime import date
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "model"))

import finalize_payload
import refresh

OLD = [("20/09/2026", "Arsenal", "Chelsea", "1", "0")]
NEW = OLD + [("28/12/2026", "Chelsea", "Arsenal", "2", "2")]


class ChooseResultsTests(unittest.TestCase):
    def test_more_complete_source_wins_whatever_the_order(self):
        self.assertEqual(refresh.choose_results([("a", OLD), ("b", NEW)], OLD), ("b", NEW))
        self.assertEqual(refresh.choose_results([("b", NEW), ("a", OLD)], OLD), ("b", NEW))

    def test_stale_source_never_replaces_a_fuller_file(self):
        self.assertEqual(refresh.choose_results([("a", OLD)], NEW), (None, NEW))

    def test_outage_keeps_the_file(self):
        self.assertEqual(refresh.choose_results([], NEW), (None, NEW))

    def test_source_with_an_unmapped_team_is_discarded_not_trimmed(self):
        text = ("Div,Date,HomeTeam,AwayTeam,FTHG,FTAG\n"
                "D1,20/12/2026,Dortmund,Mainz,1,0\n"
                "D1,20/12/2026,Nowhere FC,Mainz,1,0\n")
        with mock.patch.object(refresh, "fetch", return_value=text):
            self.assertEqual(refresh.fetch_fd_mmz("D1"), [])

    def test_football_data_rows_are_sorted_and_unplayed_rows_skipped(self):
        text = ("Div,Date,HomeTeam,AwayTeam,FTHG,FTAG\n"
                "D1,02/01/2027,Schalke 04,Mainz,1,0\n"
                "D1,20/12/2026,Paderborn,Elversberg,0,0\n"
                "D1,09/01/2027,Dortmund,Mainz,,\n")
        with mock.patch.object(refresh, "fetch", return_value=text):
            rows = refresh.fetch_fd_mmz("D1")
        self.assertEqual([r[0] for r in rows], ["20/12/2026", "02/01/2027"])


class StaleLeagueTests(unittest.TestCase):
    def tables(self, as_of):
        t = {d: {"asOf": "2026-12-28"} for d in finalize_payload.EURO_DIVS}
        t["E0"] = {"asOf": as_of}
        return t

    def test_frozen_league_is_reported(self):
        self.assertEqual(finalize_payload.stale_leagues(self.tables("2026-10-12"), date(2027, 1, 2)), ["E0"])

    def test_winter_break_and_summer_are_not(self):
        self.assertEqual(finalize_payload.stale_leagues(self.tables("2026-12-20"), date(2027, 1, 9)), [])
        self.assertEqual(finalize_payload.stale_leagues(self.tables("2026-05-24"), date(2026, 7, 9)), [])


if __name__ == "__main__":
    unittest.main()

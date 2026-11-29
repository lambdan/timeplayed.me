import datetime

from tpbackend.operations import merge_aliases, subtract_intervals
from tpbackend.storage import Game


class TestMergeAliases:
    def test_new_name_becomes_alias(self):
        assert merge_aliases(Game(name="Bla™"), Game(name="Bla")) == ["Bla™"]

    def test_same_name_is_skipped(self):
        assert merge_aliases(Game(name="Bla"), Game(name="Bla")) == []

    def test_existing_alias_is_skipped(self):
        target = Game(name="Bla", aliases=["Bla™"])
        assert merge_aliases(Game(name="Bla™"), target) == []

    def test_source_aliases_without_duplicates(self):
        source = Game(name="Bla™", aliases=["Bla", "Bla (beta)", "Bla™"])
        assert merge_aliases(source, Game(name="Bla")) == ["Bla™", "Bla (beta)"]


class TestSubtractIntervals:
    def at(self, hour):
        return datetime.datetime(2026, 11, 29, hour, tzinfo=datetime.timezone.utc)

    def test_no_cuts(self):
        assert subtract_intervals(self.at(10), self.at(12), []) == [
            (self.at(10), self.at(12))
        ]

    def test_cut_in_the_middle(self):
        assert subtract_intervals(
            self.at(10), self.at(14), [(self.at(11), self.at(12))]
        ) == [
            (self.at(10), self.at(11)),
            (self.at(12), self.at(14)),
        ]

    def test_cuts_over_the_edges(self):
        cuts = [(self.at(13), self.at(15)), (self.at(9), self.at(11))]
        assert subtract_intervals(self.at(10), self.at(14), cuts) == [
            (self.at(11), self.at(13))
        ]

    def test_overlapping_cuts(self):
        cuts = [
            (self.at(11), self.at(13)),
            (self.at(12), self.at(14)),
            (self.at(10), self.at(11)),
        ]
        assert subtract_intervals(self.at(10), self.at(15), cuts) == [
            (self.at(14), self.at(15))
        ]

    def test_all_covered(self):
        assert (
            subtract_intervals(self.at(10), self.at(12), [(self.at(9), self.at(13))])
            == []
        )

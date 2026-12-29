import datetime
import tpbackend.utils2 as utils


class TestNow:
    def test_is_utc_and_current(self):
        delta = abs((utils.now() - datetime.datetime.now(datetime.UTC)).total_seconds())
        assert delta < 0.1


class TestIsBlank:
    def test_blank(self):
        for name in ("", "  ", "\u2800\u2800", "\u3164" * 6, "\u200b\u200d"):
            assert utils.is_blank(name), repr(name)

    def test_odd_names_are_not_blank(self):
        for name in ("ᛝ", "原神", "ᡕᠵデᡁ᠊╾━", "✧", " a "):
            assert not utils.is_blank(name), repr(name)

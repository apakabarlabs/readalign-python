"""The rules and the cases belong to the leading port and live here as a copy.

Nobody reads that repository at run time, so a copy left behind would keep this port on
older behaviour with every test still green: the case that never arrived is a case these
tests do not know. So the copies are held against the leading repository itself.
"""

from pathlib import Path
from urllib.request import urlopen

import pytest
import yaml

HERE = Path(__file__).parent
ORIGIN = "https://raw.githubusercontent.com/apakabarlabs/readalign-swift/main/"
TIMEOUT = 10

# Every file copied from the leading port, as where it lives there and where it lives
# here. A new shared file is checked from the moment it is added to this list, rather
# than when somebody remembers to write a test for it.
SHARED = [
    ("Sources/ReadAlign/Resources/rules.yaml", HERE.parent / "readalign" / "rules.yaml"),
    ("Sources/ReadAlign/Resources/numbers.yaml", HERE.parent / "readalign" / "numbers.yaml"),
    ("Sources/ReadAlign/Resources/framings.yaml", HERE.parent / "readalign" / "framings.yaml"),
    *[
        (f"Tests/ReadAlignTests/Resources/{name}", HERE / "cases" / name)
        for name in (
            "align_tests.yaml",
            "figures.yaml",
            "fill_tests.yaml",
            "framing_tests.yaml",
            "hold_tests.yaml",
            "match_tests.yaml",
            "number-words.yaml",
            "number_tests.yaml",
            "pair_tests.yaml",
            "piece_tests.yaml",
            "widen_tests.yaml",
            "word_tests.yaml",
        )
    ],
]


@pytest.mark.parametrize(("there", "here"), SHARED, ids=[here.name for _, here in SHARED])
def test_the_shared_file_is_the_one_it_was_copied_from(there: str, here: Path) -> None:
    with urlopen(ORIGIN + there, timeout=TIMEOUT) as answer:
        origin = answer.read().decode("utf-8")
    stale = f"{here.name} differs from the leading port; run `make sync-yaml` in readalign-swift"
    assert here.read_text(encoding="utf-8") == origin, stale


def test_every_case_file_here_is_one_of_the_shared_ones() -> None:
    listed = {here.name for _, here in SHARED}
    found = {path.name for path in (HERE / "cases").glob("*.yaml")}
    assert found <= listed, f"case files nothing checks: {sorted(found - listed)}"


def test_every_way_of_saying_a_number_loads_as_written() -> None:
    languages = yaml.safe_load((HERE.parent / "readalign" / "numbers.yaml").read_text(encoding="utf-8"))
    for code, language in languages.items():
        for key in ("numbers", "scales", "joins"):
            for value, forms in (language.get(key) or {}).items():
                assert type(value) is int, f"{code} {key}: {value!r} is not a number"
                assert all(type(form) is str for form in forms), f"{code} {key} {value}: {forms!r}"
        for key in ("marks", "signs"):
            for mark, forms in (language.get(key) or {}).items():
                assert all(type(form) is str for form in forms), f"{code} {key} {mark}: {forms!r}"
        for key in ("one", "groups", "elideZeroAfter"):
            assert all(type(form) is str for form in language.get(key) or []), f"{code} {key}"
        ordinal = language.get("ordinal") or {}
        for key in ("endings", "marks"):
            assert all(type(form) is str for form in ordinal.get(key) or []), f"{code} ordinal {key}"
        for value, stems in (ordinal.get("stems") or {}).items():
            assert type(value) is int and all(type(stem) is str for stem in stems), f"{code} ordinal {value}"

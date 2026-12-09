from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from .words import clusters, fold, has_figures, is_figure, is_punctuation, is_sign, normalize

HUNDRED = 100
THOUSAND = 1000
YEARS_END = 10_000
GROUP_SIZE = 3
PAUSE = "|"
MOST_READINGS = 100_000
PAIR = 2


@dataclass(frozen=True)
class Saying:
    head: str
    last: str
    value: int
    words: int

    @property
    def whole(self) -> str:
        return self.head + self.last


@dataclass(frozen=True)
class Readings:
    parted: frozenset[str]
    longest: int
    said: frozenset[str] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "said", frozenset(reading.replace(PAUSE, "") for reading in self.parted))


@dataclass(frozen=True)
class Figures:
    groups: tuple[str, ...]
    marks: tuple[str, ...]
    sign: str | None


Run = Figures | str


def plain(form: str) -> str:
    return fold(normalize(form))


def count(form: str) -> int:
    return len(form.split())


def _figures_in(characters: list[str], index: int) -> tuple[tuple[str, ...], tuple[str, ...], int]:
    groups = [""]
    marks: list[str] = []
    while index < len(characters):
        current = characters[index]
        if is_figure(current):
            groups[-1] += current
        elif is_punctuation(current) and index + 1 < len(characters) and is_figure(characters[index + 1]):
            marks.append(current)
            groups.append("")
        else:
            break
        index += 1
    return tuple(groups), tuple(marks), index


def runs(word: str) -> list[Run] | None:
    token = clusters(word)
    found: list[Run] = []
    pending_sign: str | None = None
    letters = ""
    index = 0

    def close_letters() -> None:
        nonlocal letters
        said = plain(letters)
        if said:
            found.append(said)
        letters = ""

    while index < len(token):
        character = token[index]
        if is_figure(character):
            close_letters()
            groups, marks, index = _figures_in(token, index)
            sign, pending_sign = pending_sign, None
            if index < len(token) and is_sign(token[index]):
                if sign is not None:
                    return None
                sign = token[index]
                index += 1
            found.append(Figures(groups, marks, sign))
            continue
        if is_sign(character) and index + 1 < len(token) and is_figure(token[index + 1]):
            close_letters()
            pending_sign = character
        elif not plain(character):
            close_letters()
        else:
            letters += character
        index += 1
    close_letters()
    if not any(isinstance(run, Figures) for run in found):
        return None
    return found


@lru_cache(maxsize=1)
def _languages() -> dict[str, dict]:
    text = (Path(__file__).parent / "numbers.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


def language_codes() -> list[str]:
    return sorted(_languages())


class UnsayableLanguageError(ValueError):
    def __init__(self, code: str, reason: str) -> None:
        super().__init__(f"numbers.yaml: {code} {reason}")


class Numerals:
    """How one language says a number, read from numbers.yaml."""

    def __init__(self, code: str) -> None:
        language = _languages()[code]
        self.numbers: dict[int, list[str]] = language["numbers"]
        self.scales: dict[int, list[str]] = language.get("scales") or {}
        self.one: list[str] = language.get("one") or []
        self.joins: dict[int, list[str]] = language.get("joins") or {}
        self.pairs: bool = language.get("pairs") is True
        self.marks: dict[str, list[str]] | None = language.get("marks")
        self.groups: list[str] | None = language.get("groups")
        self.ordinal: dict | None = language.get("ordinal")
        self.signs: dict[str, list[str]] | None = language.get("signs")
        if not self.scales:
            raise UnsayableLanguageError(code, "says its numbers up to no scale")
        if self.pairs and HUNDRED not in self.scales:
            raise UnsayableLanguageError(code, "says pairs but has no scale of 100 for two zeros")
        self.limit = THOUSAND * max(self.scales)

    @classmethod
    def of(cls, code: str) -> "Numerals | None":
        return cls(code) if code in _languages() else None

    def reads(self, token: str, words: str) -> bool:
        readings = self.readings(token)
        return readings is not None and plain(words) in readings.said

    def agree(self, written: str, said: str) -> bool:
        left, right = normalize(written), normalize(said)
        if left == right:
            return True
        one, other = self.readings(written), self.readings(said)
        if one is not None and other is not None:
            return not one.parted.isdisjoint(other.parted)
        if one is not None:
            return not has_figures(right) and plain(said) in one.said
        if other is not None:
            return not has_figures(left) and plain(written) in other.said
        return False

    def readings(self, token: str) -> Readings | None:
        cut = runs(token)
        if cut is None:
            return None
        sayings = {Saying("", "", 0, 0)}
        index = 0
        while index < len(cut):
            run = cut[index]
            if isinstance(run, Figures):
                ordinal_only = False
                following = cut[index + 1] if index + 1 < len(cut) else None
                if (
                    isinstance(following, str)
                    and self.ordinal is not None
                    and any(mark and plain(mark) == following for mark in self.ordinal["marks"])
                ):
                    ordinal_only = True
                    index += 1
                options = self._number(run, ordinal_only=ordinal_only)
                if options is None or len(options) > MOST_READINGS:
                    return None
            else:
                options = [Saying("", run, 0, 1)]
            sayings = {
                Saying(before.whole + option.head, option.last, option.value, before.words + option.words)
                for before in sayings
                for option in options
            }
            if len(sayings) > MOST_READINGS:
                return None
            index += 1
        if not sayings:
            return None
        return Readings(frozenset(saying.whole for saying in sayings), max(saying.words for saying in sayings))

    def _number(self, run: Figures, *, ordinal_only: bool) -> list[Saying] | None:
        cardinal: set[Saying] = set()
        if not run.marks:
            cardinal |= self._figures(run.groups[0])
        else:
            cardinal |= self._grouped(run) or set()
            marked, grouped_then_marked = self._marked(run), self._grouped_then_marked(run)
            if marked is None or grouped_then_marked is None:
                return None
            cardinal |= marked | grouped_then_marked
        if not cardinal or len(cardinal) > MOST_READINGS:
            return None
        said: list[Saying] = []
        if self.ordinal is not None:
            if not ordinal_only:
                said.extend(cardinal)
            if ordinal_only or "" in self.ordinal["marks"]:
                said.extend(ordinal for saying in cardinal for ordinal in self._ordinals(saying))
        else:
            if ordinal_only:
                return None
            said.extend(cardinal)
        if run.sign is None:
            return said
        forms = (self.signs or {}).get(run.sign)
        if forms is None:
            return None
        return [
            Saying(saying.whole, plain(form), saying.value, saying.words + count(form))
            for saying in said
            for form in forms
        ]

    def _ordinals(self, saying: Saying) -> list[Saying]:
        assert self.ordinal is not None
        listed = (self.ordinal.get("stems") or {}).get(saying.value)
        stems = [plain(stem) for stem in listed] if listed is not None else [saying.last]
        return [
            Saying(saying.head, stem + plain(ending), saying.value, saying.words)
            for stem in stems
            for ending in self.ordinal["endings"]
        ]

    def _grouped(self, run: Figures) -> set[Saying] | None:
        if (
            self.groups is None
            or not all(mark in self.groups for mark in run.marks)
            or not all(len(group) == GROUP_SIZE for group in run.groups[1:])
        ):
            return None
        return self._figures("".join(run.groups))

    def _grouped_then_marked(self, run: Figures) -> set[Saying] | None:
        last = run.marks[-1]
        if len(run.marks) < PAIR or self.groups is None or last in self.groups or last not in (self.marks or {}):
            return set()
        grouped = self._grouped(Figures(run.groups[:-1], run.marks[:-1], None))
        if grouped is None:
            return set()
        return self._marked_after(grouped, (last,), run.groups[-1:])

    def _marked(self, run: Figures) -> set[Saying] | None:
        if self.marks is None or not all(mark in self.marks for mark in run.marks):
            return set()
        return self._marked_after(self._figures(run.groups[0]), run.marks, run.groups[1:])

    def _marked_after(self, start: set[Saying], marks: tuple[str, ...], groups: tuple[str, ...]) -> set[Saying] | None:
        assert self.marks is not None
        sayings = start
        for mark, group in zip(marks, groups, strict=True):
            forms = self.marks[mark]
            after = self._figures(group)
            following: set[Saying] = set()
            for saying in sayings:
                for form in forms:
                    spoken = PAUSE if form == "" else plain(form)
                    for rest in after:
                        following.add(
                            Saying(
                                saying.whole + spoken + rest.head,
                                rest.last,
                                rest.value,
                                saying.words + count(form) + rest.words,
                            )
                        )
                if "" in forms and set(group) == {"0"}:
                    following.add(saying)
                if len(following) > MOST_READINGS:
                    return None
            sayings = following
        return sayings

    def _figures(self, digits: str) -> set[Saying]:
        zeros = len(digits) - len(digits.lstrip("0"))
        leading = min(zeros, len(digits) - 1)
        rest = digits[leading:]
        if len(rest) > len(str(self.limit)) or int(rest) >= self.limit:
            return set()
        value = int(rest)
        sayings = set(self.cardinal(value))
        if self.pairs and HUNDRED <= value < YEARS_END and len(rest) >= GROUP_SIZE:
            sayings |= set(self._pairs(rest))
        if not leading:
            return sayings
        return {
            Saying(plain(form) * leading + saying.head, saying.last, saying.value, count(form) * leading + saying.words)
            for saying in sayings
            for form in self.numbers.get(0, [])
        }

    def _pairs(self, digits: str) -> list[Saying]:
        head, tail = digits[:-2], digits[-2:]
        if tail == "00":
            after = [Saying("", plain(form), HUNDRED, count(form)) for form in self.scales[HUNDRED]]
        else:
            after = list(self._figures(tail))
        return [
            Saying(before.whole + rest.head, rest.last, rest.value, before.words + rest.words)
            for before in self.cardinal(int(head))
            for rest in after
        ]

    def cardinal(self, value: int) -> list[Saying]:
        if value in self.numbers:
            return [Saying("", plain(form), value, count(form)) for form in self.numbers[value]]
        reached = [scale for scale in self.scales if scale <= value]
        if reached:
            scale = max(reached)
            counted_value = value // scale
            counted = self.cardinal(counted_value)
            if counted_value == 1:
                counted += [Saying("", plain(form), 1, count(form)) for form in self.one]
            scaled = [
                Saying(counting.whole, plain(form), scale, counting.words + count(form))
                for counting in counted
                for form in self.scales[scale]
            ]
            return self._joined(scaled, counted_value * scale, value % scale)
        below = [listed for listed in self.numbers if listed < value]
        if not below:
            return []
        largest = max(below)
        return self._joined(self.cardinal(largest), largest, value - largest)

    def _joined(self, before: list[Saying], part: int, rest: int) -> list[Saying]:
        if rest == 0:
            return before
        keys = [key for key in self.joins if key <= part]
        joins = self.joins[max(keys)] if keys else [""]
        after = self.cardinal(rest)
        return [
            Saying(
                saying.whole + plain(join) + following.head,
                following.last,
                following.value,
                saying.words + count(join) + following.words,
            )
            for saying in before
            for join in joins
            for following in after
        ]

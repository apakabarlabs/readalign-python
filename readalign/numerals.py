from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from .said import NOTHING, All, Automaton, Either, Pause, Said, Word, can_be_nothing, either, longest
from .words import clusters, fold, has_figures, is_figure, is_punctuation, is_sign, normalize

HUNDRED = 100
THOUSAND = 1000
YEARS_END = 10_000
GROUP_SIZE = 3
PAIR = 2


class Readings:
    """Every way a token may be said, checked against a run of words as it is read."""

    def __init__(self, said: Said) -> None:
        self.longest = longest(said)
        self._parted = Automaton(said, keeping_pauses=True)
        self._spoken = Automaton(said, keeping_pauses=False)

    def says(self, words: str) -> bool:
        return self._spoken.accepts(words)

    def shares(self, other: "Readings") -> bool:
        return self._parted.meets(other._parted)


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
        return readings is not None and readings.says(plain(words))

    def agree(self, written: str, said: str) -> bool:
        left, right = normalize(written), normalize(said)
        if left == right:
            return True
        one, other = self.readings(written), self.readings(said)
        if one is not None and other is not None:
            return one.shares(other)
        if one is not None:
            return not has_figures(right) and one.says(plain(said))
        if other is not None:
            return not has_figures(left) and other.says(plain(written))
        return False

    def readings(self, token: str) -> Readings | None:
        cut = runs(token)
        if cut is None:
            return None
        parts: list[Said] = []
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
                said = self._number(run, ordinal_only=ordinal_only)
                if said is None:
                    return None
                parts.append(said)
            else:
                parts.append(Word(run, 1, 0))
            index += 1
        return Readings(All(tuple(parts)))

    def _words(self, forms: list[str], value: int) -> Said:
        return Either(tuple(Word(plain(form), count(form), value) for form in forms))

    def _number(self, run: Figures, *, ordinal_only: bool) -> Said | None:
        if not run.marks:
            cardinal = self._figures(run.groups[0])
        else:
            found = [self._grouped(run.groups, run.marks), self._marked(run), self._grouped_then_marked(run)]
            cardinal = either([said for said in found if said is not None])
        if cardinal is None:
            return None
        options: list[Said] = []
        if self.ordinal is not None:
            if not ordinal_only:
                options.append(cardinal)
            if ordinal_only or "" in self.ordinal["marks"]:
                made = self._ordinal(cardinal)
                if made is not None:
                    options.append(made)
        elif not ordinal_only:
            options.append(cardinal)
        said = either(options)
        if said is None or run.sign is None:
            return said
        forms = (self.signs or {}).get(run.sign)
        if forms is None:
            return None
        return All((said, self._words(forms, 0)))

    def _ordinal(self, said: Said) -> Said | None:
        assert self.ordinal is not None
        if isinstance(said, Word):
            if not said.text:
                return None
            listed = (self.ordinal.get("stems") or {}).get(said.value)
            stems = [plain(stem) for stem in listed] if listed is not None else [said.text]
            return Either(
                tuple(
                    Word(stem + plain(ending), said.words, said.value)
                    for stem in stems
                    for ending in self.ordinal["endings"]
                )
            )
        if isinstance(said, Pause):
            return None
        if isinstance(said, Either):
            return either([made for made in map(self._ordinal, said.options) if made is not None])
        if not said.parts:
            return None
        before, last = said.parts[:-1], said.parts[-1]
        options: list[Said] = []
        made = self._ordinal(last)
        if made is not None:
            options.append(All((*before, made)))
        if can_be_nothing(last):
            earlier = self._ordinal(All(before))
            if earlier is not None:
                options.append(earlier)
        return either(options)

    def _grouped(self, groups: tuple[str, ...], marks: tuple[str, ...]) -> Said | None:
        if (
            self.groups is None
            or not all(mark in self.groups for mark in marks)
            or not all(len(group) == GROUP_SIZE for group in groups[1:])
        ):
            return None
        return self._figures("".join(groups))

    def _grouped_then_marked(self, run: Figures) -> Said | None:
        last = run.marks[-1]
        if len(run.marks) < PAIR or self.groups is None or last in self.groups or last not in (self.marks or {}):
            return None
        grouped = self._grouped(run.groups[:-1], run.marks[:-1])
        if grouped is None:
            return None
        return self._marked_after(grouped, (last,), run.groups[-1:])

    def _marked(self, run: Figures) -> Said | None:
        if self.marks is None or not all(mark in self.marks for mark in run.marks):
            return None
        first = self._figures(run.groups[0])
        if first is None:
            return None
        return self._marked_after(first, run.marks, run.groups[1:])

    def _marked_after(self, start: Said, marks: tuple[str, ...], groups: tuple[str, ...]) -> Said | None:
        assert self.marks is not None
        parts: list[Said] = [start]
        for mark, group in zip(marks, groups, strict=True):
            forms = self.marks[mark]
            options: list[Said] = []
            after = self._figures(group)
            if after is not None:
                said = tuple(Pause() if form == "" else Word(plain(form), count(form), 0) for form in forms)
                options.append(All((Either(said), after)))
            if "" in forms and set(group) == {"0"}:
                options.append(NOTHING)
            step = either(options)
            if step is None:
                return None
            parts.append(step)
        return All(tuple(parts))

    def _figures(self, digits: str) -> Said | None:
        zeros = len(digits) - len(digits.lstrip("0"))
        leading = min(zeros, len(digits) - 1)
        rest = digits[leading:]
        if len(rest) > len(str(self.limit)) or int(rest) >= self.limit:
            return None
        value = int(rest)
        number = self.cardinal(value)
        if number is None:
            return None
        if self.pairs and HUNDRED <= value < YEARS_END and len(rest) >= GROUP_SIZE:
            paired = self._pairs(rest)
            if paired is not None:
                number = Either((number, paired))
        if not leading:
            return number
        zero = tuple(Word(plain(form) * leading, count(form) * leading, 0) for form in self.numbers.get(0, []))
        return All((Either(zero), number))

    def _pairs(self, digits: str) -> Said | None:
        head, tail = digits[:-2], digits[-2:]
        first = self.cardinal(int(head))
        after = self._words(self.scales[HUNDRED], HUNDRED) if tail == "00" else self._figures(tail)
        if first is None or after is None:
            return None
        return All((first, after))

    def cardinal(self, value: int) -> Said | None:
        if value in self.numbers:
            return self._words(self.numbers[value], value)
        reached = [scale for scale in self.scales if scale <= value]
        if reached:
            scale = max(reached)
            counted_value = value // scale
            counted = [said for said in [self.cardinal(counted_value)] if said is not None]
            if counted_value == 1:
                counted.append(self._words(self.one, 1))
            counting = either(counted)
            if counting is None:
                return None
            scaled = All((counting, self._words(self.scales[scale], scale)))
            return self._joined(scaled, counted_value * scale, value % scale)
        below = [listed for listed in self.numbers if listed < value]
        if not below:
            return None
        largest = max(below)
        before = self.cardinal(largest)
        return None if before is None else self._joined(before, largest, value - largest)

    def _joined(self, before: Said, part: int, rest: int) -> Said | None:
        if rest == 0:
            return before
        keys = [key for key in self.joins if key <= part]
        joins = self.joins[max(keys)] if keys else [""]
        after = self.cardinal(rest)
        return None if after is None else All((before, self._words(joins, 0), after))

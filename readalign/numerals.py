import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache, lru_cache
from pathlib import Path

import yaml

from .said import NOTHING, All, Automaton, Either, Ordinal, Pause, Said, Word, either, longest, ordinal_longest
from .words import clusters, fold, has_figures, is_figure, is_letter, is_punctuation, is_sign, normalize

HUNDRED = 100
THOUSAND = 1000
YEARS_END = 10_000
GROUP_SIZE = 3
PAIR = 2
TEN = 10


class Readings:
    """Every way a token may be said, checked against a run of words as it is read."""

    def __init__(self, parts: list[Said], literal: Said, plain: Callable[[str], str], *, letter_names: bool) -> None:
        self.longest = longest(All(tuple(parts)))
        self._plain = plain
        self._parted = Automaton(literal, keeping_pauses=True)
        self._spoken = Automaton(literal, keeping_pauses=False)
        self._sections = (
            [Automaton(part, keeping_pauses=False) for part in parts] if letter_names and len(parts) > 1 else []
        )

    def says(self, words: str) -> bool:
        tokens = [part for word in words.split() if (part := self._plain(word))]
        if self._spoken.accepts("".join(tokens)):
            return True
        if not self._sections or len(tokens) < len(self._sections):
            return False
        starts = {0}
        for section in self._sections:
            ends: set[int] = set()
            for start in starts:
                text = ""
                for index in range(start, len(tokens)):
                    text += tokens[index]
                    if section.accepts(text):
                        ends.add(index + 1)
            starts = ends
        return len(tokens) in starts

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
        said = normalize(letters)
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

    def __init__(self, code: str, *, roman_and_letter_codes: bool = False) -> None:
        language = _languages()[code]
        self.code = code
        self.numbers: dict[int, list[str]] = language["numbers"]
        self.scales: dict[int, list[str]] = language.get("scales") or {}
        self.one: list[str] = language.get("one") or []
        self.joins: dict[int, list[str]] = language.get("joins") or {}
        self.pairs: bool = language.get("pairs") is True
        self.roman_places: list[list[str]] = (language.get("romanPlaces") or []) if roman_and_letter_codes else []
        self.roman_min_length: int = language.get("romanMinLength", 1)
        self.letter_names: dict[str, list[str]] = (language.get("letterNames") or {}) if roman_and_letter_codes else {}
        self.preserve_letters: set[str] = set(language.get("preserveLetters") or [])
        self.marks: dict[str, list[str]] | None = language.get("marks")
        self.elide_zero_after: list[str] = language.get("elideZeroAfter", [])
        self.groups: list[str] | None = language.get("groups")
        self.ordinal: dict | None = language.get("ordinal")
        self.signs: dict[str, list[str]] | None = language.get("signs")
        if not self.scales:
            raise UnsayableLanguageError(code, "says its numbers up to no scale")
        if self.pairs and HUNDRED not in self.scales:
            raise UnsayableLanguageError(code, "says pairs but has no scale of 100 for two zeros")
        self.limit = THOUSAND * max(self.scales)

    @classmethod
    def of(cls, code: str, *, roman_and_letter_codes: bool = False) -> "Numerals | None":
        return cls(code, roman_and_letter_codes=roman_and_letter_codes) if code in _languages() else None

    def values(self, word: str) -> frozenset[int]:
        """Integer readings of one token.

        Word forms cover 0 through 99 and the numbers and scales listed in the language
        table. A percentage keeps its printed value.
        """
        cut = runs(self.number_token(word))
        if cut is None:
            return _number_words(self.code).get(self.plain(word), frozenset())
        first, *rest = cut
        if (
            not isinstance(first, Figures)
            or len(rest) > 1
            or (rest and not self._is_ordinal_mark(rest[0]))
            or (first.marks and self._grouped(first.groups, first.marks) is None)
            or self.readings(word) is None
        ):
            return frozenset()
        return frozenset({int("".join(first.groups))})

    def _is_ordinal_mark(self, run: Run) -> bool:
        return (
            isinstance(run, str)
            and self.ordinal is not None
            and any(mark and self.plain(mark) == self.plain(run) for mark in self.ordinal["marks"])
        )

    def figures(self, text: str) -> str:
        """The text with every number the language's table reads written in figures.

        The longest number at each word is replaced and everything else is kept, punctuation
        included. A lone word for one stays a word, since it may also be an article or a
        pronoun. An ordinal takes the language's mark.
        """
        return _Phrase(self, text).figures()

    def _rendered(self, total: int, lead: int | None, words: str) -> str | None:
        direct = self._render(total, words)
        if direct is not None:
            return direct
        if not self.pairs or lead is None or lead >= HUNDRED or total - lead >= HUNDRED:
            return None
        return self._render(lead * HUNDRED + (total - lead), words)

    def _render(self, value: int, words: str) -> str | None:
        digits = str(value)
        cardinal = self._figures(digits) if value < self.limit else None
        if cardinal is None:
            return None
        text = self.plain(words)
        if Automaton(cardinal, keeping_pauses=False).accepts(text):
            return digits
        ordered = self._ordinal(cardinal) if self.ordinal is not None else None
        if ordered is None or not Automaton(ordered, keeping_pauses=False).accepts(text):
            return None
        marks = self.ordinal["marks"]
        if "" in marks:
            return digits + "."
        if value % HUNDRED in (11, 12, 13):
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(value % TEN, "th")
        return digits + suffix if suffix in marks else None

    def reads(self, token: str, words: str) -> bool:
        readings = self.readings(token)
        return readings is not None and readings.says(words)

    def agree(self, written: str, said: str) -> bool:
        left, right = normalize(written), normalize(said)
        if left == right:
            return True
        one, other = self.readings(written), self.readings(said)
        if one is not None and other is not None:
            return one.shares(other)
        if one is not None:
            return not has_figures(right) and one.says(said)
        if other is not None:
            return not has_figures(left) and other.says(written)
        return False

    def plain(self, form: str) -> str:
        return self.reading_form(normalize(form))

    def reading_form(self, normalized: str) -> str:
        if not self.preserve_letters:
            return fold(normalized)
        return "".join(letter if letter in self.preserve_letters else fold(letter) for letter in clusters(normalized))

    def number_token(self, token: str) -> str:
        if len(token) < self.roman_min_length:
            return token
        remaining = token
        value = 0
        for place in self.roman_places:
            digit, prefix = next(
                (digit, prefix) for digit, prefix in reversed(list(enumerate(place))) if remaining.startswith(prefix)
            )
            remaining = remaining[len(prefix) :]
            value = value * 10 + digit
        return str(value) if not remaining and value else token

    def readings(self, token: str) -> Readings | None:
        cut = runs(self.number_token(token))
        if cut is None:
            return None
        parts: list[Said] = []
        literal_parts: list[Said] = []
        index = 0
        while index < len(cut):
            run = cut[index]
            if isinstance(run, Figures):
                ordinal_only = False
                if index + 1 < len(cut) and self._is_ordinal_mark(cut[index + 1]):
                    ordinal_only = True
                    index += 1
                said = self._number(run, ordinal_only=ordinal_only)
                if said is None:
                    return None
                literal = spoken = said
            else:
                literal = Word(self.plain(run), 1, 0)
                spoken = self._letters(run, literal)
            parts.append(spoken)
            literal_parts.append(literal)
            index += 1
        return Readings(parts, All(tuple(literal_parts)), self.plain, letter_names=bool(self.letter_names))

    def _letters(self, run: str, literal: Said) -> Said:
        letters = clusters(run)
        if not all(letter in self.letter_names for letter in letters):
            return literal
        names = All(tuple(self._words(self.letter_names[letter], 0) for letter in letters))
        return Either((literal, names))

    def _words(self, forms: list[str], value: int) -> Said:
        return Either(tuple(Word(self.plain(form), count(form), value) for form in forms))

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
        if ordinal_longest(said) is None:
            return None
        stems = {value: tuple(map(plain, forms)) for value, forms in (self.ordinal.get("stems") or {}).items()}
        return Ordinal(said, stems, tuple(map(plain, self.ordinal["endings"])))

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
                said = tuple(Pause() if form == "" else Word(self.plain(form), count(form), 0) for form in forms)
                options.append(All((Either(said), after)))
            if mark in self.elide_zero_after and set(group) == {"0"}:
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
        zero = tuple(Word(self.plain(form) * leading, count(form) * leading, 0) for form in self.numbers.get(0, []))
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
        decade = value // TEN * TEN
        largest = decade if decade > 0 and decade in self.numbers else max(below)
        before = self.cardinal(largest)
        return None if before is None else self._joined(before, largest, value - largest)

    def _joined(self, before: Said, part: int, rest: int) -> Said | None:
        if rest == 0:
            return before
        keys = [key for key in self.joins if key <= part]
        joins = self.joins[max(keys)] if keys else [""]
        after = self.cardinal(rest)
        return None if after is None else All((before, self._words(joins, 0), after))


@cache
def _number_words(code: str) -> dict[str, frozenset[int]]:
    numerals = Numerals(code)
    found: dict[str, set[int]] = {}
    for value in set(range(HUNDRED)) | set(numerals.numbers) | set(numerals.scales):
        cardinal = numerals.cardinal(value)
        if cardinal is None:
            continue
        forms = [cardinal]
        ordinal = numerals._ordinal(cardinal) if numerals.ordinal is not None else None
        if ordinal is not None:
            forms.append(ordinal)
        for text in Automaton(Either(tuple(forms)), keeping_pauses=False).spellings():
            if text:
                found.setdefault(text, set()).add(value)
    return {text: frozenset(values) for text, values in found.items()}


#: Unicode's White_Space property. `str.isspace` would also take U+001C to U+001F, which
#: are separators of information rather than space, and the leading port does not.
WHITE_SPACE = frozenset(
    "\t\n\v\f\r \x85\xa0\u1680\u2028\u2029\u202f\u205f\u3000" + "".join(map(chr, range(0x2000, 0x200B)))
)
NEWLINES = frozenset("\n\v\f\r\x85\u2028\u2029")
#: Kept inside a word, so that `thirty-four` and `'two'` are cut as one piece each.
INSIDE_WORDS = frozenset("-'’")


def _is_number(cluster: str) -> bool:
    return cluster[0].isnumeric()


def _in_word(cluster: str) -> bool:
    return is_letter(cluster) or _is_number(cluster)


def _among(word: str, forms: list[str]) -> bool:
    found = unicodedata.normalize("NFC", word)
    return any(unicodedata.normalize("NFC", form) == found for form in forms)


@dataclass
class _Sum:
    total: int = 0
    group: int = 0

    def add(self, value: int, *, scale: bool) -> bool:
        if not scale:
            self.group += value
        elif value == THOUSAND:
            if self.total > 0:
                return False
            self.total = max(self.group, 1) * value
            self.group = 0
        else:
            if self.group >= value:
                return False
            self.group = max(self.group, 1) * value
        return True


class _Phrase:
    """One text cut into words, each kept as where it starts and ends among the text's letters."""

    def __init__(self, numerals: Numerals, text: str) -> None:
        self.numerals = numerals
        self.characters = clusters(text)
        self.tokens: list[tuple[int, int]] = []
        start = 0
        for end in range(len(self.characters) + 1):
            if end < len(self.characters) and (_in_word(self.characters[end]) or self.characters[end] in INSIDE_WORDS):
                continue
            inside = [index for index in range(start, end) if _in_word(self.characters[index])]
            if inside:
                self.tokens.append((inside[0], inside[-1] + 1))
            start = end + 1

    def text(self, start: int, end: int) -> str:
        return "".join(self.characters[start:end])

    def token(self, index: int) -> str:
        return self.text(*self.tokens[index])

    def gap(self, before: int, after: int) -> str:
        return self.text(self.tokens[before][1], self.tokens[after][0])

    def figures(self) -> str:
        output: list[str] = []
        cursor = 0
        index = 0
        while index < len(self.tokens):
            start, end = self.tokens[index]
            if all(_is_number(character) for character in self.characters[start:end]):
                found: tuple[int, str] | None = (index, self.text(start, end))
            else:
                found = self._number(index)
            if found is not None:
                fraction = self._fraction(found[0])
                if fraction is not None:
                    found = (fraction[0], found[1] + fraction[1])
                percent = self._percent(found[0])
                if percent is not None:
                    found = (percent, found[1] + "%")
                if found != (index, "1"):
                    output.append(self.text(cursor, start))
                    index, figures = found
                    cursor = self.tokens[index][1]
                    output.append(figures)
                    if figures.endswith(".") and self.characters[cursor : cursor + 1] == ["."]:
                        cursor += 1
            index += 1
        output.append(self.text(cursor, len(self.characters)))
        return "".join(output)

    def _fraction(self, after: int) -> tuple[int, str] | None:
        if after + 2 >= len(self.tokens):
            return None
        word = self.token(after + 1).lower()
        mark = next((mark for mark, forms in (self.numerals.marks or {}).items() if _among(word, forms)), None)
        if mark is None or self.gap(after, after + 1) != " " or self.gap(after + 1, after + 2) != " ":
            return None
        tail = self._number(after + 2)
        if tail is None or not all(_is_number(character) for character in clusters(tail[1])):
            return None
        return tail[0], mark + tail[1]

    def _percent(self, after: int) -> int | None:
        for form in (self.numerals.signs or {}).get("%", []):
            end = after + count(form)
            if end < len(self.tokens):
                said = self.text(self.tokens[after][1], self.tokens[end][1]).lower()
                if _among(said, [" " + form]):
                    return end
        return None

    def _is_word(self, start: int, index: int) -> bool:
        first, last = self.tokens[index]
        if any(_is_number(character) for character in self.characters[first:last]):
            return False
        if index == start:
            return True
        gap = self.characters[self.tokens[index - 1][1] : first]
        return all(character[0] in WHITE_SPACE and character[0] not in NEWLINES for character in gap)

    def _number(self, start: int) -> tuple[int, str] | None:
        numerals = self.numerals
        best: tuple[int, str] | None = None
        total = _Sum()
        lead: int | None = None
        joining = False
        for index in range(start, len(self.tokens)):
            if not self._is_word(start, index):
                break
            token = self.token(index)
            lowered = token.lower()
            if index == start and _among(lowered, numerals.one):
                continue
            options = numerals.values(token)
            if len(options) != 1:
                if (
                    not joining
                    and lead is not None
                    and any(_among(lowered, forms) for forms in numerals.joins.values())
                ):
                    joining = True
                    continue
                break
            (value,) = options
            joining = False
            if not total.add(value, scale=value in numerals.scales):
                break
            spelled = self.text(self.tokens[start][0], self.tokens[index][1])
            digits = numerals._rendered(total.total + total.group, lead, spelled)
            if digits is None:
                if value == 0 and index == start + 1 and numerals.pairs:
                    continue
                break
            if lead is None:
                lead = value
            best = (index, digits)
        return best

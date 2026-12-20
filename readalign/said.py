"""The ways a number is said, kept as the choices each word offers rather than listed."""

from __future__ import annotations

from dataclasses import dataclass, field

PAUSE = "|"


@dataclass(frozen=True)
class Word:
    text: str
    words: int
    value: int


@dataclass(frozen=True)
class Pause:
    pass


@dataclass(frozen=True)
class All:
    parts: tuple[Said, ...]


@dataclass(frozen=True)
class Either:
    options: tuple[Said, ...]


@dataclass(frozen=True)
class Ordinal:
    said: Said
    stems: dict[int, tuple[str, ...]] = field(hash=False)
    endings: tuple[str, ...]


Said = Word | Pause | All | Either | Ordinal

NOTHING = All(())


def either(options: list[Said]) -> Said | None:
    if not options:
        return None
    return options[0] if len(options) == 1 else Either(tuple(options))


def can_be_nothing(said: Said) -> bool:
    if isinstance(said, Word):
        return not said.text
    if isinstance(said, (Pause, Ordinal)):
        return False
    if isinstance(said, All):
        return all(can_be_nothing(part) for part in said.parts)
    return any(can_be_nothing(option) for option in said.options)


def ending(parts: tuple[Said, ...]) -> list[bool]:
    after = True
    found = [False] * len(parts)
    for index in reversed(range(len(parts))):
        found[index] = after
        after = after and can_be_nothing(parts[index])
    return found


def ordinal_longest(said: Said) -> int | None:
    if isinstance(said, Word):
        return said.words if said.text else None
    if isinstance(said, (Pause, Ordinal)):
        return None
    if isinstance(said, Either):
        return max((made for made in map(ordinal_longest, said.options) if made is not None), default=None)
    best: int | None = None
    before = 0
    for part, last in zip(said.parts, ending(said.parts), strict=True):
        made = ordinal_longest(part) if last else None
        if made is not None:
            best = max(best or 0, before + made)
        before += longest(part)
    return best


def longest(said: Said) -> int:
    if isinstance(said, Word):
        return said.words
    if isinstance(said, Pause):
        return 0
    if isinstance(said, Ordinal):
        return ordinal_longest(said.said) or 0
    if isinstance(said, All):
        return sum(longest(part) for part in said.parts)
    return max((longest(option) for option in said.options), default=0)


class Automaton:
    def __init__(self, said: Said, *, keeping_pauses: bool) -> None:
        self.steps: list[list[tuple[str | None, int]]] = [[]]
        self.keeping_pauses = keeping_pauses
        self.end = self._build(said, 0)

    def _state(self) -> int:
        self.steps.append([])
        return len(self.steps) - 1

    def _chain(self, text: str, start: int) -> int:
        reached = start
        for character in text:
            following = self._state()
            self.steps[reached].append((character, following))
            reached = following
        return reached

    def _build(self, said: Said, start: int) -> int:
        if isinstance(said, Word):
            return self._chain(said.text, start)
        if isinstance(said, Pause):
            return self._chain(PAUSE, start) if self.keeping_pauses else start
        if isinstance(said, All):
            reached = start
            for part in said.parts:
                reached = self._build(part, reached)
            return reached
        joined = self._state()
        if isinstance(said, Ordinal):
            self._build_ordinal(said.said, said, start, joined)
            return joined
        for option in said.options:
            reached = self._build(option, start)
            self.steps[reached].append((None, joined))
        return joined

    def _build_ordinal(self, said: Said, ordinal: Ordinal, start: int, end: int) -> None:
        if isinstance(said, Word):
            if not said.text:
                return
            for stem in ordinal.stems.get(said.value, (said.text,)):
                for made in ordinal.endings:
                    self.steps[self._chain(stem + made, start)].append((None, end))
        elif isinstance(said, Either):
            for option in said.options:
                self._build_ordinal(option, ordinal, start, end)
        elif isinstance(said, All):
            reached = start
            for index, (part, last) in enumerate(zip(said.parts, ending(said.parts), strict=True)):
                if last:
                    self._build_ordinal(part, ordinal, reached, end)
                if index < len(said.parts) - 1:
                    reached = self._build(part, reached)

    def _closure(self, states: set[int]) -> set[int]:
        found = set(states)
        waiting = list(states)
        while waiting:
            current = waiting.pop()
            for character, following in self.steps[current]:
                if character is None and following not in found:
                    found.add(following)
                    waiting.append(following)
        return found

    def spellings(self) -> set[str]:
        found: set[str] = set()
        waiting = [(0, "")]
        while waiting:
            state, text = waiting.pop()
            if state == self.end:
                found.add(text)
                continue
            waiting.extend((following, text + (character or "")) for character, following in self.steps[state])
        return found

    def accepts(self, text: str) -> bool:
        states = self._closure({0})
        for character in text:
            following = {to for state in states for on, to in self.steps[state] if on == character}
            if not following:
                return False
            states = self._closure(following)
        return self.end in states

    def meets(self, other: Automaton) -> bool:
        seen = {(0, 0)}
        waiting = [(0, 0)]

        def visit(pair: tuple[int, int]) -> None:
            if pair not in seen:
                seen.add(pair)
                waiting.append(pair)

        while waiting:
            mine, theirs = waiting.pop()
            if mine == self.end and theirs == other.end:
                return True
            for character, following in self.steps[mine]:
                if character is None:
                    visit((following, theirs))
                    continue
                for on, to in other.steps[theirs]:
                    if on == character:
                        visit((following, to))
            for on, to in other.steps[theirs]:
                if on is None:
                    visit((mine, to))
        return False

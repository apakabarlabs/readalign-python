"""The ways a number is said, kept as the choices each word offers rather than listed."""

from __future__ import annotations

from dataclasses import dataclass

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


Said = Word | Pause | All | Either

NOTHING = All(())


def either(options: list[Said]) -> Said | None:
    if not options:
        return None
    return options[0] if len(options) == 1 else Either(tuple(options))


def can_be_nothing(said: Said) -> bool:
    if isinstance(said, Word):
        return not said.text
    if isinstance(said, Pause):
        return False
    if isinstance(said, All):
        return all(can_be_nothing(part) for part in said.parts)
    return any(can_be_nothing(option) for option in said.options)


def longest(said: Said) -> int:
    if isinstance(said, Word):
        return said.words
    if isinstance(said, Pause):
        return 0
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
        for option in said.options:
            reached = self._build(option, start)
            self.steps[reached].append((None, joined))
        return joined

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

from collections.abc import Callable
from typing import TYPE_CHECKING

from .rules import rules
from .words import WordMatch, clusters, compound_parts, fold, has_figures, normalize, similarity

if TYPE_CHECKING:
    from .numerals import Numerals, Readings

Equivalent = Callable[[str, str, str | None], bool]

PAIR = 2
"""Two rows or columns of the table, which is what a join needs to look back at.

Not a tuned value: a pair is two by arithmetic. How far a join may reach on the
heard side is `join_span` in the rules.
"""


class Alignment:
    def __init__(
        self,
        expected: list[str],
        heard: list[str],
        threshold: float,
        equivalent: Equivalent | None = None,
        numerals: "Numerals | None" = None,
    ) -> None:
        self.expected = [normalize(word) for word in expected]
        self.heard = [normalize(word) for word in heard]
        self.threshold = threshold
        self.equivalent = equivalent
        self.numeric_plain = numerals.reading_form if numerals is not None else fold
        self.printed_parts = [compound_parts(word) for word in expected]
        self.expected_readings: list[Readings | None] = [
            numerals.readings(word) if numerals is not None else None for word in expected
        ]
        self.heard_readings: list[Readings | None] = [
            numerals.readings(word) if numerals is not None else None for word in heard
        ]

    @property
    def join_threshold(self) -> float:
        return max(self.threshold, rules().join_floor)

    def joinable(self, words: list[str]) -> bool:
        return all(word and not has_figures(word) for word in words)

    def same_number(self, row: int, column: int) -> bool:
        written, said = self.expected[row], self.heard[column]
        if written == said:
            return True
        written_readings, said_readings = self.expected_readings[row], self.heard_readings[column]
        if written_readings is not None and said_readings is not None:
            return written_readings.shares(said_readings)
        if written_readings is not None:
            return not has_figures(said) and written_readings.says(said)
        if said_readings is not None:
            return not has_figures(written) and said_readings.says(written)
        return False

    def written_together(self, parts: list[str], token: str) -> bool:
        if not has_figures(token) and not any(has_figures(part) for part in parts):
            return False
        return bool(token) and all(parts) and self.numeric_plain("".join(parts)) == self.numeric_plain(token)

    def said(self, parts: list[str], readings: "Readings") -> bool:
        return self.joinable(parts) and readings.says(" ".join(parts))

    def vouched(self, written: str, said: str, after: str | None) -> bool:
        return self.equivalent is not None and self.equivalent(written, said, after)

    def vouches(self, written: list[str], heard: list[str], after: str | None) -> bool:
        return all(written) and all(heard) and self.vouched("".join(written), "".join(heard), after)

    def preceding(self, row: int, back: int) -> str | None:
        return self.expected[row - back] if row >= back else None

    def worth(self, likeness: float, bar: float) -> float:
        return likeness if likeness >= bar else rules().mismatch_penalty

    def straight(self, row: int, column: int) -> float:
        if self.vouched(self.expected[row], self.heard[column], self.preceding(row, 1)):
            return 1.0
        if self.is_numeric_pair(row, column):
            return 1.0 if self.same_number(row, column) else rules().mismatch_penalty
        return self.worth(similarity(self.expected[row], self.heard[column]), self.threshold)

    def is_numeric_pair(self, row: int, column: int) -> bool:
        return (
            self.expected_readings[row] is not None
            or self.heard_readings[column] is not None
            or has_figures(self.expected[row])
            or has_figures(self.heard[column])
        )

    def joined_heard(self, row: int, column: int, span: int) -> float:
        parts = self.heard[column - span + 1 : column + 1]
        if self.written_together(parts, self.expected[row]):
            return 1.0
        readings = self.expected_readings[row]
        if readings is not None:
            return 1.0 if self.said(parts, readings) else float("-inf")
        if has_figures(self.expected[row]):
            return float("-inf")
        if self.says_part_by_part(row, column - span + 1, span):
            return 1.0
        if any(has_figures(part) for part in parts):
            vouched = self.vouches([self.expected[row]], parts, self.preceding(row, 1))
            return 1.0 if vouched else rules().mismatch_penalty
        if not self.joinable(parts) or not self.expected[row]:
            return rules().mismatch_penalty
        joined = "".join(parts)
        if self.vouched(self.expected[row], joined, self.preceding(row, 1)):
            return 1.0
        if span > self.spans(row):
            return float("-inf")
        return self.worth(similarity(self.expected[row], joined), self.join_threshold)

    def joined_expected(self, row: int, column: int, span: int) -> float:
        parts = self.expected[row - span + 1 : row + 1]
        if self.written_together(parts, self.heard[column]):
            return 1.0
        readings = self.heard_readings[column]
        if readings is not None:
            return 1.0 if self.said(parts, readings) else float("-inf")
        if has_figures(self.heard[column]):
            vouched = self.vouches(parts, [self.heard[column]], self.preceding(row, span))
            return 1.0 if span <= rules().vouched_join_span and vouched else float("-inf")
        if span > rules().vouched_join_span:
            return 1.0 if self.spelled_out(parts, self.heard[column]) else float("-inf")
        if not self.joinable(parts) or not self.heard[column]:
            return rules().mismatch_penalty
        joined = "".join(parts)
        if self.vouched(joined, self.heard[column], self.preceding(row, span)):
            return 1.0
        if span > PAIR:
            return 1.0 if self.spelled_out(parts, self.heard[column]) else float("-inf")
        return self.worth(similarity(joined, self.heard[column]), self.join_threshold)

    def spelled_out(self, parts: list[str], heard: str) -> bool:
        return self.joinable(parts) and bool(heard) and fold("".join(parts)) == fold(heard)

    def joined_expected_spans(self, row: int, column: int) -> range:
        readings = self.heard_readings[column]
        longest = readings.longest if readings is not None else 0
        return range(PAIR, min(row, max(rules().vouched_join_span, len(clusters(self.heard[column])), longest)) + 1)

    def joined_pair(self, row: int, column: int) -> float:
        pair_written = self.expected[row - 1 : row + 1]
        pair_said = self.heard[column - 1 : column + 1]
        if not self.joinable(pair_written) or not self.joinable(pair_said):
            return rules().mismatch_penalty
        written = "".join(pair_written)
        said = "".join(pair_said)
        if self.vouched(written, said, self.preceding(row, 2)):
            return 1.0
        for back in range(PAIR):
            if self.is_numeric_pair(row - back, column - back) and not self.same_number(row - back, column - back):
                return rules().mismatch_penalty
        return self.worth(similarity(written, said), self.join_threshold)

    def says_part_by_part(self, row: int, first: int, span: int) -> bool:
        printed = self.printed_parts[row]
        return (
            len(printed) == span > 1
            and all(self.says(part, first + offset) for offset, part in enumerate(printed))
            and any(self.heard_readings[first + offset] is not None for offset in range(span))
        )

    def says(self, part: str, column: int) -> bool:
        readings = self.heard_readings[column]
        if readings is not None:
            return not has_figures(part) and readings.says(part)
        return fold(self.heard[column]) == fold(part)

    def spans(self, row: int) -> int:
        return max(rules().join_span, len(self.printed_parts[row]))

    def considered_spans(self, row: int) -> range:
        readings = self.expected_readings[row]
        longest = readings.longest if readings is not None else 0
        figures = len(clusters(self.expected[row])) if has_figures(self.expected[row]) else 0
        return range(PAIR, max(self.spans(row), rules().vouched_join_span, longest, figures) + 1)

    def scores(self) -> list[list[float]]:
        gap = rules().gap_penalty
        rows, columns = len(self.expected), len(self.heard)
        score = [[0.0] * (columns + 1) for _ in range(rows + 1)]
        for row in range(1, rows + 1):
            score[row][0] = row * gap
        for column in range(1, columns + 1):
            score[0][column] = column * gap

        for row in range(1, rows + 1):
            for column in range(1, columns + 1):
                best = score[row - 1][column - 1] + self.straight(row - 1, column - 1)
                best = max(best, score[row - 1][column] + gap)
                best = max(best, score[row][column - 1] + gap)
                for span in self.considered_spans(row - 1):
                    if column >= span:
                        reached = score[row - 1][column - span]
                        best = max(best, reached + self.joined_heard(row - 1, column - 1, span))
                for span in self.joined_expected_spans(row, column - 1):
                    best = max(
                        best,
                        score[row - span][column - 1] + self.joined_expected(row - 1, column - 1, span),
                    )
                if row >= PAIR and column >= PAIR:
                    best = max(best, score[row - PAIR][column - PAIR] + self.joined_pair(row - 1, column - 1))
                score[row][column] = best
        return score

    def matches(self, score: list[list[float]]) -> list[WordMatch]:
        found: list[WordMatch] = []
        row, column = len(self.expected), len(self.heard)
        while row > 0 and column > 0:
            (rows_back, columns_back), made = self.step(score, row, column)
            if made is not None:
                found.append(made)
            row, column = row - rows_back, column - columns_back
        found.reverse()
        return found

    Step = tuple[tuple[int, int], WordMatch | None]

    def step(self, score: list[list[float]], row: int, column: int) -> "Alignment.Step":
        cell = score[row][column]

        straight = self.straight(row - 1, column - 1)
        if cell == score[row - 1][column - 1] + straight:
            one = WordMatch(range(row - 1, row), range(column - 1, column))
            return (1, 1), self.recorded(straight, self.threshold, one)

        span = self.joined_span(score, cell, row, column)
        if span is not None:
            worth = self.joined_heard(row - 1, column - 1, span)
            spread = WordMatch(range(row - 1, row), range(column - span, column))
            return (1, span), self.recorded(worth, self.join_threshold, spread)

        if row >= PAIR and column >= PAIR:
            worth = self.joined_pair(row - 1, column - 1)
            if cell == score[row - PAIR][column - PAIR] + worth:
                both = WordMatch(range(row - PAIR, row), range(column - PAIR, column))
                return (PAIR, PAIR), self.recorded(worth, self.join_threshold, both)

        span = self.joined_expected_span(score, cell, row, column)
        if span is not None:
            worth = self.joined_expected(row - 1, column - 1, span)
            written = WordMatch(range(row - span, row), range(column - 1, column))
            return (span, 1), self.recorded(worth, self.join_threshold, written)

        if cell == score[row - 1][column] + rules().gap_penalty:
            return (1, 0), None
        return (0, 1), None

    def recorded(self, worth: float, bar: float, made: WordMatch) -> WordMatch | None:
        return made if worth >= bar else None

    def joined_span(self, score: list[list[float]], cell: float, row: int, column: int) -> int | None:
        return next(
            (
                span
                for span in self.considered_spans(row - 1)
                if column >= span
                and cell == score[row - 1][column - span] + self.joined_heard(row - 1, column - 1, span)
            ),
            None,
        )

    def joined_expected_span(self, score: list[list[float]], cell: float, row: int, column: int) -> int | None:
        return next(
            (
                span
                for span in self.joined_expected_spans(row, column - 1)
                if cell == score[row - span][column - 1] + self.joined_expected(row - 1, column - 1, span)
            ),
            None,
        )

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from .rules import rules


@dataclass(frozen=True)
class RecognizedWord:
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class WordSpan:
    start: float
    end: float


@dataclass(frozen=True)
class WordMatch:
    expected: range
    heard: range


def is_letter(cluster: str) -> bool:
    return cluster[0].isalpha() or unicodedata.category(cluster[0]) == "Nl"


MARKS = frozenset({"Mn", "Me", "Mc"})
ZERO_WIDTH_NON_JOINER = "\u200c"
ZERO_WIDTH_JOINER = "\u200d"


def joins_on(character: str, last: str) -> bool:
    """Whether this belongs to the letter being read rather than starting the next one."""
    if unicodedata.category(character) in MARKS or character in (ZERO_WIDTH_NON_JOINER, ZERO_WIDTH_JOINER):
        return True
    return rules().joins(last) and character.isalpha()


def clusters(word: str) -> list[str]:
    """Cut a word into the pieces a reader sees as one character each.

    Cut by the rules this library shares rather than by whatever the platform carries,
    because every platform carries a different answer and a different vintage of it: one
    cuts a zero-width joiner away from the word it joins, another breaks a joined pair of
    consonants in two. Sharing the rules is what keeps the ports reading one word.
    """
    found: list[str] = []
    letter = ""
    for character in word:
        if letter and not joins_on(character, letter[-1]):
            found.append(letter)
            letter = ""
        letter += character
    if letter:
        found.append(letter)
    return found


PERCENT_SIGNS = frozenset("%‰")


def is_figure(character: str) -> bool:
    """Whether this is one of the figures 0 to 9, the only digits a number is read from."""
    return len(character) == 1 and "0" <= character <= "9"


def has_figures(word: str) -> bool:
    return any(is_figure(character) for character in word)


def is_sign(character: str) -> bool:
    """Whether this is a sign that stays in a token beside figures: a currency sign, % or ‰."""
    return len(character) == 1 and (unicodedata.category(character) == "Sc" or character in PERCENT_SIGNS)


def is_punctuation(character: str) -> bool:
    """Whether this is a mark that stays in a token between two figures, as in 4.30."""
    return len(character) == 1 and unicodedata.category(character).startswith("P") and character not in PERCENT_SIGNS


def letters(word: str) -> list[str]:
    lowered = unicodedata.normalize("NFC", word).lower()
    return [cluster for cluster in clusters(lowered) if is_letter(cluster)]


def normalize(word: str) -> str:
    found = clusters(unicodedata.normalize("NFC", word).lower())

    def figure_at(index: int) -> bool:
        return 0 <= index < len(found) and is_figure(found[index])

    def sign_at(index: int) -> bool:
        return is_sign(found[index]) and (figure_at(index - 1) or figure_at(index + 1))

    return "".join(
        cluster
        for index, cluster in enumerate(found)
        if is_letter(cluster)
        or figure_at(index)
        or sign_at(index)
        or (figure_at(index - 1) and figure_at(index + 1) and is_punctuation(cluster))
    )


def printed_parts(word: str) -> int:
    return max(len(compound_parts(word)), 1)


def compound_parts(word: str) -> list[str]:
    return [part for part in word.split("-") if part]


#: A token carrying one of these opens a word; they are part of no word.
OPENS_A_WORD = frozenset("▁| \t\n")

#: What the recogniser could not spell at all, which belongs in no word.
UNHEARD = "<unk>"


def spoken(tokens: Sequence[RecognizedWord]) -> list[RecognizedWord]:
    """Gather a recogniser's tokens into the words they spell.

    A recogniser answers in tokens, not in words: `be`, `aut`, `y's`. Where one word ends
    and the next begins is the recogniser's convention, not the caller's, and every side
    that reads the same model has to read that convention the same way -- otherwise one
    returns `beauty's` where another returns `beautys` and a third splits the word in two,
    and the three cannot be held against each other however alike they heard the sound.

    Each word is timed from the token it opens with to the one it closes with. Marks at
    either end of a word are left off: a word the model wrote `increase,` is the word
    `increase`, and the comma is the model's punctuation rather than anything it heard.
    Marks inside a word stay, because `beauty's` and `self-substantial` are words and
    `beautys` is not.
    """
    words: list[RecognizedWord] = []
    text = ""
    start = 0.0
    end = 0.0
    for token in tokens:
        for character in token.text.replace(UNHEARD, ""):
            if character in OPENS_A_WORD:
                if text:
                    words.append(RecognizedWord(text=text, start=start, end=end))
                    text = ""
                continue
            if not text:
                start = token.start
            text += character
            end = token.end
    if text:
        words.append(RecognizedWord(text=text, start=start, end=end))
    return [trimmed for trimmed in (_trimmed(word) for word in words) if trimmed is not None]


SAID_CATEGORIES = frozenset("LMN")


def _trimmed(word: RecognizedWord) -> RecognizedWord | None:
    found = [(point, is_figure(cluster)) for cluster in clusters(word.text) for point in cluster]

    def stays(index: int, neighbour: int) -> bool:
        point = found[index][0]
        if unicodedata.category(point)[0] in SAID_CATEGORIES:
            return True
        return is_sign(point) and 0 <= neighbour < len(found) and found[neighbour][1]

    start, end = 0, len(found)
    while start < end and not stays(start, start + 1):
        start += 1
    while end > start and not stays(end - 1, end - 2):
        end -= 1
    text = "".join(point for point, _ in found[start:end])
    return RecognizedWord(text=text, start=word.start, end=word.end) if start < end else None


def fold(word: str) -> str:
    kept = [character for character in unicodedata.normalize("NFD", word) if not rules().lifts(character)]
    lifted = unicodedata.normalize("NFC", "".join(kept))
    listed = rules().folded_letters
    return "".join(listed.get(character, character) for character in lifted)


def similarity(left: str, right: str) -> float:
    return letter_similarity(fold(left), fold(right))


def letter_similarity(left: str, right: str) -> float:
    """Compare normalized spellings without folding any more marks."""
    if left == right:
        return 1.0
    if not left or not right:
        return 0.0
    written = clusters(left)
    said = clusters(right)
    return 1 - edit_distance(written, said) / max(len(written), len(said))


def edit_distance(left: list[str], right: list[str]) -> int:
    previous = list(range(len(right) + 1))
    for row, left_character in enumerate(left, start=1):
        current = [row]
        for column, right_character in enumerate(right, start=1):
            current.append(
                min(
                    current[column - 1] + 1,
                    previous[column] + 1,
                    previous[column - 1] + (left_character != right_character),
                )
            )
        previous = current
    return previous[-1]

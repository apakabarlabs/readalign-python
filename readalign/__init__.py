from .aligner import align, pair
from .alignment import Equivalent
from .framing import Framing
from .numerals import Numerals, language_codes
from .pieces import UnevenPiecesError, cuts, heard, joined, pauses
from .rules import rules
from .silence import energy_frames, held, speech_level, speech_threshold, widened
from .weighting import EnglishSyllableWeighting, EvenWeighting, SpeechWeighting
from .words import (
    RecognizedWord,
    WordMatch,
    WordSpan,
    fold,
    is_figure,
    is_punctuation,
    is_sign,
    letter_similarity,
    normalize,
    printed_parts,
    spoken,
)

__version__ = "0.34.0"
__all__ = [
    "EnglishSyllableWeighting",
    "Equivalent",
    "EvenWeighting",
    "Framing",
    "Numerals",
    "RecognizedWord",
    "SpeechWeighting",
    "UnevenPiecesError",
    "WordMatch",
    "WordSpan",
    "align",
    "cuts",
    "energy_frames",
    "fold",
    "heard",
    "held",
    "is_figure",
    "is_punctuation",
    "is_sign",
    "joined",
    "language_codes",
    "letter_similarity",
    "normalize",
    "pair",
    "pauses",
    "printed_parts",
    "rules",
    "speech_level",
    "speech_threshold",
    "spoken",
    "widened",
]

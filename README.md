[![Tests](https://github.com/apakabarlabs/readalign-python/actions/workflows/tests.yml/badge.svg)](https://github.com/apakabarlabs/readalign-python/actions/workflows/tests.yml)
[![Documentation](https://github.com/apakabarlabs/readalign-python/actions/workflows/documentation.yml/badge.svg)](https://apakabarlabs.github.io/readalign-python/readalign.html)
# readalign-python

Lines a speech recogniser's output up against the text that was read, and says when each word of that text was spoken.

This is not transcription. The words are known in advance; the recogniser is only asked where they are, and it will get some of them wrong. So words are matched by how alike they look on paper rather than by equality, and a word left unmatched has its time interpolated from the words around it.

This is a Python port of [readalign-swift](https://github.com/apakabarlabs/readalign-swift). The tuned numbers and the cases both libraries are held to are synced from its `make sync-yaml`, so the two cannot quietly drift apart.

## What it handles

- **A misheard word.** `stowage` comes back as `stoage`, `harbour` as `harbor`. Matched on similarity, so the word keeps its own time.
- **A mark the recogniser wrote without its diacritics.** `čaša` comes back as `casa`, `łódź` as `lodz`. Likeness is measured with the marks lifted, or a short word in a language that uses them would not be found at all.
- **A word boundary in the wrong place.** `shouldst owe` comes back as `should stow`: the same sound, the gap moved one consonant cluster. Matched as a pair, on a stricter bar than a single word.
- **One written word heard as several**, and **several written words heard as one**.
- **A word nobody said.** A gap costs less than a bad pair, so a false start or an `um` is passed over instead of being pushed into a neighbouring word.
- **A run of words the recogniser dropped.** Their time is shared across the gap they left, by speech weight.
- **A number in figures on one side and in words on the other.** `34` against `thirty-four`, `1996` against `mil novecientos noventa y seis`, given the language: `pair(..., numerals=Numerals("spa"))`. How each language says a number is `numbers.yaml`, synced from the Swift library, whose README describes it under "Numbers".

## Use

```python
from readalign import RecognizedWord, align

spans = align(
    expected=["From", "fairest", "creatures", "we", "desire", "increase"],
    heard=[
        RecognizedWord("from", 0.00, 0.32),
        RecognizedWord("farest", 0.32, 0.81),
        RecognizedWord("creatures", 0.81, 1.44),
        RecognizedWord("we", 1.44, 1.60),
        RecognizedWord("desire", 1.60, 2.08),
        RecognizedWord("increase", 2.08, 2.72),
    ],
    duration=3.0,
)

assert spans[1].start == 0.32
assert spans[1].end == 0.81
```

One span per expected word, in seconds, in reading order. What a word is on the page — which line it sits in, which of its letters get painted — stays with the caller.

A recording nothing was heard in comes back empty rather than with a span per word, because every span would be a guess dressed as a measurement:

```python
from readalign import align

assert align(expected=["From", "fairest"], heard=[], duration=3.0) == []
```

Words go in **as they are printed**, hyphens and elision marks and all: the parts of a hyphenated compound are counted before the marks are taken off, and a compound heard as three words cannot be matched without that count.

To ask only which word came back as which, without times:

```python
from readalign import pair

matches = pair(
    expected=["hearts", "shouldst", "owe"],
    heard=["hearts", "should", "stow"],
    threshold=0.6,
)

# the pair whose boundary moved comes back as one match
assert any(m.expected == range(1, 3) and m.heard == range(1, 3) for m in matches)
```

### Recogniser patches

`pair` and `align` both take an optional `equivalent`, called as `(written, heard, the written word before it)`. It is for pairs a particular recogniser reliably gets wrong in a way likeness cannot carry, and it is asked with either side joined up as well. Homophones are the common case: read aloud, `queue` comes back written `cue` and `rustle` comes back `Russell`, and those readings are good however little the spellings share.

```python
from readalign import pair

matches = pair(
    expected=["the", "heir"],
    heard=["the", "air"],
    threshold=0.6,
    equivalent=lambda written, heard, after: (written, heard) == ("heir", "air"),
)

assert any(m.expected == range(1, 2) for m in matches)
```

### Holding a word open through the silence after it

A recogniser marks where a word stops being audible, not where the voice has finished with it, so a passage played to the mark stops a hair short of itself. Give it the samples and the marks come back carried to the quiet:

```python
from readalign import WordSpan, held

samples = [0.5] * 1500 + [0.0] * 1000 + [0.5] * 2000 + [0.0] * 1000

spans = held([WordSpan(0.05, 0.10)], samples, sample_rate=10000)

assert spans[0].end > 0.10
```

### Cutting one word out with the quiet around it

A recogniser also marks a word from where it is sure of it, which is past the consonant the word opens with: the burst of a `c` or a `ch` is quieter than the voice and comes before the vowel. Cut at the marks, `crime` is heard as `prime`. `widened` moves each start back through the quiet before the word and each end on through the quiet after it, stopping where the recording speaks again. Neither edge passes the middle of the gap to the neighbouring mark, the ends of the recording, or `hold_limit` from its own mark, and an edge with no quiet before any of those stays where it was. So does an edge that would move by less than `least_widening`: a few milliseconds change nothing a listener hears, but they change what a recogniser answers about the cut. Two words marked edge to edge share that edge, and where it falls inside a sound it goes first to the middle of the nearest pause within `hold_limit`: read as a list in one breath, the next word's opening `s` or `f` sounds before its mark, and a cut at the mark ends the earlier word on it. The edge goes no further than the middle of either word, so a short word keeps the pause after it.

```python
from readalign import WordSpan, widened

room, burst, voice = [0.001] * 2000, [0.003] * 500, [0.5] * 1500
samples = room + burst + voice + room

spans = widened([WordSpan(0.25, 0.40)], samples, sample_rate=10000)

assert spans[0].start < 0.20
```

### Hearing one recording in several framings

What a recogniser answers for one and the same speech turns on the silence around it, and a speaker starts and stops a recording wherever they please. `Framing.all()` lists every lead silence of the shared `framings.yaml` with every tail silence of it, leads first, and `framed` puts one of them around the samples, each side counted to the nearest whole sample. `silence(sample_rate)` gives those two counts to a caller that keeps its samples in a buffer of its own. Hearing a recording in all of them, and reading what it was heard as over all of them, answers for the speech rather than for one framing of it.

```python
from readalign import Framing

framings = Framing.all()
framed = framings[1].framed([0.5, -0.5], sample_rate=10)

assert len(framings) == 16
assert framed == [0.5, -0.5, 0.0, 0.0]
```

### Writing a phrase with its numbers in figures

`Numerals.figures` gives a second spelling of a phrase, with every number the language's table reads written in figures and everything else, punctuation included, kept. A lone word for one stays a word, because it can also be an article or a pronoun.

```python
from readalign import Numerals

numbers = Numerals("eng")

assert numbers.figures("Forty-two of the seventy first prints, one by one.") == "42 of the 71st prints, one by one."
```

### Telling a number from a word

`Numerals.values` gives the numbers one token reads as in the language, written in words or in figures, cardinal, ordinal or with a percent sign; a token that is not a number gives an empty set. Words cover 0 through 99 and the numbers and scales the language lists. A code that mixes letters and figures stays a code, and a decimal fraction gives nothing. To compare two tokens, use `agree`.

```python
from readalign import Numerals

numbers = Numerals("eng")

assert numbers.values("sixty-two") == numbers.values("62nd") == numbers.values("62%") == {62}
assert numbers.values("sixties") == numbers.values("K9") == numbers.values("6.5") == set()
```

### Other languages

Time is shared out among unmatched words by a weighting. `EnglishSyllableWeighting` counts vowel groups less a silent final `e`; `EvenWeighting` gives every word the same share, which is what a language it cannot count should use until someone writes one for it. Anything with a `weight(word)` method will do.

```python
from readalign import EvenWeighting, RecognizedWord, align

spans = align(
    expected=["kuća", "čaša", "šuma"],
    heard=[
        RecognizedWord("kuca", 0.0, 0.8),
        RecognizedWord("casa", 1.0, 1.8),
        RecognizedWord("suma", 2.0, 2.8),
    ],
    duration=4.0,
    weighting=EvenWeighting(),
)

assert spans[1].start == 1.0
```

## Install

```
pip install git+https://github.com/apakabarlabs/readalign-python@v0.33.0
```

Not on PyPI yet, so a consumer takes it from the tag.

The API at 0.17.0 is not settled and may change without a major version.

## Develop

```bash
make install
make test
make lint
make docs        # the API reference, into build/docs
make -C ../readalign-swift sync-yaml   # after the rules or cases change there
```

## Documentation

The [API reference](https://apakabarlabs.github.io/readalign-python/readalign.html)
is generated from the public API on every push to `main`.

## Lines of Code

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/apakabarlabs/readalign-python/main/.github/loc-history-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/apakabarlabs/readalign-python/main/.github/loc-history-light.svg">
  <img alt="Lines of Code graph" src="https://raw.githubusercontent.com/apakabarlabs/readalign-python/main/.github/loc-history-light.svg">
</picture>

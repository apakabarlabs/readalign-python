# Changelog

## 0.34.0

### Added
- `Framing.all()` lists the silences a recording is heard again in, every lead of
  the shared `framings.yaml` with every tail of it, leads first. `Framing.framed(samples,
  sample_rate)` puts one of them around the samples, and `Framing.silence(sample_rate)`
  counts the samples of silence on each side for a caller that keeps its own buffer, such
  as a NumPy array.

## 0.33.0

### Fixed
- `pair` and `align` ask `equivalent` before ruling out a join whose heard side has
  figures. A recogniser that writes "fall for" as `fall4`, or "fortnight" as `4 night`,
  is now matched when the patch vouches for that spelling. Without a patch such a join is
  still refused, and upgrading needs no code changes.

## 0.32.0

### Fixed
- `Numerals.figures(text)` keeps a symbol that only looks like a letter, such as the
  circled `ⓐ`, beside the number it touches: `ⓐtwo` becomes `ⓐ2`. The Swift and Kotlin
  versions used to drop it; this version only shares their new test cases, and
  upgrading needs no code changes.

## 0.31.0

### Added
- `Numerals.figures(text)` writes a phrase a second time with its numbers in figures,
  for instance to give a recogniser both spellings. Get a `Numerals` for a language
  with `Numerals("eng")`, or with `Numerals.of("eng")`, which answers `None` for a
  language it does not know (`language_codes()` lists them). Pass any text; what comes
  back is the same text with every number that language's table reads written in
  digits, punctuation and every other word kept as they were. Ordinals take the
  language's mark, a percentage keeps its sign, and a lone word for one stays a word
  because it can also be an article or a pronoun. In English, `Forty-two of the
  seventy first prints, one by one.` becomes `42 of the 71st prints, one by one.`
  Upgrading needs no code changes.

## 0.30.0

### Added
- `Numerals("eng").values(word)` tells which numbers one word or one written number
  stands for in that language, as a set of integers, empty when it is not a number. It
  answers for number words from zero to ninety-nine, for the other numbers and the
  units such as `hundred` and `thousand` that the language's number table lists, and
  for their ordinal forms; and for figures with a suffix such as `st` or a percent
  sign. `seventy-one`, `seventy-first`, `71st` and `71%` all give `{71}`, while
  `seventies`, the code `C4` and the fraction `7.5` give an empty set. Use it to tell
  two spellings of one number from two different numbers. Upgrading needs no code
  changes.

## 0.28.1

### Fixed
- Type checkers read the library's annotations. The package now carries the `py.typed`
  marker; without it mypy reported `readalign` as untyped and took everything imported
  from it for `Any`. Nothing changes at run time.

## 0.28.0

### Added
- `letter_similarity` compares normalized spellings without folding additional marks.
- Pass `roman_and_letter_codes=True` to `Numerals` or `Numerals.of` to match Roman
  numerals in Spanish and Polish and spoken letter names in Spanish codes.
- Polish numeral matching covers cardinals, percentages and selected ordinal
  year readings, including 2018 and 2021.
- Roman numerals require uppercase. Polish Roman numerals must have at least two letters.

### Fixed
- Compound cardinals use the exact decade as their base when available. For
  example, Polish `22` reads as `dwadzieścia dwa`.
- Spanish code matching keeps `ñ` distinct from `n` and `ü` distinct from `u`.

## 0.27.0

### Fixed
- Serbian numeral matching reads `9-8` as `devet osam` when speech recognition
  joins adjacent numbers with a hyphen. Zero is still spoken, so `9-0` reads
  `devet nula`. No caller changes are needed.

## 0.26.0

### Fixed
- `pair` and `align`, given `numerals`, pair a word printed with hyphens with its parts
  heard as separate words when a heard part is in figures: `twelve-hour` pairs with
  `12 hour`. Before, the figures kept the heard parts from being joined, and the printed
  word was left unpaired. Every heard part has to say its printed part: figures the
  number word, and any other part the same letters, so `twelve-hour` pairs with neither
  `20 hour` nor `12 hours`. Your code needs no change: raise the version.

## 0.25.0

### Added
- `Numerals(language)` says how a language says a number, from `numbers.yaml`, shared by
  every port; `eng`, `spa` and `srp` are there. `Numerals.of(code)` answers `None` for a
  language that is not, while `Numerals(code)` raises `KeyError` for it, and
  `language_codes()` lists those that are.
  Languages are named by their ISO 639-3 codes; `srp` is Serbian in Latin script.
- `pair` and `align` take `numerals`. With it, a token with figures matches the
  words that say it, on either side and however many words they take: `34` matches
  `thirty-four`, `1996` matches `mil novecientos noventa y seis`, `21st` matches
  `twenty-first`, `$12` matches `twelve dollars`. Two tokens with figures match when they
  say the same number: `4:30` and `4.30`, `1,000` and `1000`.
- `Numerals.reads(token, words)` and `Numerals.agree(written, said)` answer the same
  question for one token, for a caller that decides what counts as said.
- `is_figure`, `is_sign` and `is_punctuation` tell whether a character is a figure, a sign or a mark that a token with figures
  keeps, for a tokenizer that cuts words the way this library reads them.

### Changed
- `normalize` keeps figures, a punctuation mark between two of them and a currency sign,
  `%` or `‰` touching them: `34` stays `34`, `2.5` stays `2.5`, `$12` stays `$12` and no
  longer equals `12`. A token with figures is no longer passed over as empty; it matches
  only the same figures, or the words that say it, and never by likeness, so `1983` no
  longer pairs with `1985`.
- `spoken` keeps a currency sign, `%` or `‰` touching figures: `$12,` is `$12`.
- A token with figures matches words heard apart that, joined, are the token written
  together, with or without `numerals`: `COVID-19` matches `COVID 19`.
- A heard word is asked against as many written words as it has characters, counted
  as every word is compared and no longer as code points, so all three ports give the
  same alignment where a word has combining marks or letters outside the Basic
  Multilingual Plane.
- A word that mixes letters and figures matches only the same word, with or without
  numerals: `COVID-19` no longer matches a heard `COVID`, nor `B2` a heard `B`.
- `equivalent` is given words normalised the new way, with figures, signs and marks
  between figures kept, and is not asked about a run joined for a token with figures: a
  patch keyed `covid` for `COVID-19` no longer applies.
- `spoken` keeps combining marks at the end of a word, as the Swift port already did:
  `है` keeps its vowel sign.
- No code change is needed to upgrade. Without `numerals`, a number heard in figures and
  printed in words is unmatched, as before, and a number with a sign no longer matches the
  same figures without it; figures heard for the same printed figures
  now match where they were passed over. The Swift and Kotlin ports change the same way
  in 0.25.0; Kotlin's `align` takes the numerals inside `language: SpokenLanguage`.

## 0.24.0

### Changed
- `pair` and `align` match any number of written words against one heard word when the
  heard word is exactly those words run together: a recogniser that hears "a nurse at"
  and writes "anurseat", or runs a whole line into one word, no longer leaves the words
  unmatched. The comparison ignores case, punctuation and Latin accents, as every match
  does; it does not forgive a single other letter. Before, more than two written words
  matched one heard word only when the caller's `equivalent` patch table listed them.
- A heard word that is similar to the joined words but not identical still joins at most
  two of them, at the join bar of 0.9 similarity as before, and `equivalent` is still
  asked about runs of at most `vouched_join_span` (six) words.
- No code change is needed to upgrade. Results change where a recogniser ran three or
  more words into one: those words now come back matched instead of missed. The Python
  and Kotlin ports change the same way in 0.24.0.

## 0.23.0

### Changed
- `widened` moves a cut two words share into the middle of the pause it lies in, not
  only a cut inside a sound. A cut on the last quiet frame before the next word, or a
  frame past the end of a pause, played the first sound of the next word with the
  earlier one, or took the quiet opening of a word such as an `r` or `m` from it. A cut
  counts as lying in a pause when it is no further from one than `least_widening`
  (30 ms), and it stays put when the middle is closer than that. The move is bounded by
  the middles of the two words, not by `hold_limit`. Two words whose timestamps leave a
  gap inside one pause
  also meet in its middle, rather than in the middle of the gap: running `widened`
  again over its own output no longer moves those cuts.
- No code change is needed to upgrade, but most cuts between words with a pause between
  them move. Over 1,199 recordings of a lexical trainer in six languages, 9,828 cuts,
  the cuts closer than 30 ms to speech fell from 1,147 to 77, and no cut moved into
  sound.

## 0.22.1

### Fixed
- The package reports its own version again. The 0.22.0 release still declared 0.21.0,
  so `pip install -r requirements.txt` over an existing 0.21.0 kept 0.21.0 and the
  0.22.0 change never arrived. If you installed 0.22.0 that way, check
  `readalign.__version__` and install 0.22.1. The Swift and Kotlin ports were not
  affected and have no 0.22.1.

## 0.22.0

### Changed
- `widened` also moves a cut between two words that falls inside a sound when the
  recogniser left a gap between their timestamps, not only when the earlier word's end
  equals the next word's start. A word that begins with a vowel usually gets a start
  timestamp about 0.2 s into the vowel, while the word before ends where the vowel
  begins, so the cut fell inside the vowel and clipped the start of the word. The two
  words now share one cut in the middle of the pause before the vowel. To find that
  pause, a word end inside a sound searches forward and a word start searches backward;
  words whose timestamps overlap are left as they are.
- No code change is needed to upgrade, but cuts can move: across the 154 recorded
  sonnets of the test corpus, 35 of about 17,500 word boundaries moved, 22 of them out
  of sound and none into it.

## 0.21.0

### Changed
- `speech_threshold` no longer counts anything quieter than 2% of the recording's voice
  level as speech (`quiet_below_voice` in `rules.yaml`). A synthesised recording with
  stretches of exact digital silence set the noise floor at zero, so the faint hiss in
  every pause counted as speech and no pause was found. Recordings of real speech keep
  their thresholds: none of the 154 sonnets of the test corpus falls below 3%.
- `widened` moves the cut shared by two adjacent words, where the earlier word's end
  timestamp equals the next word's start, into the middle of the nearest pause when that
  cut falls inside a sound. It moves at most `hold_limit` (0.6 s) and no further than the
  middle of either word. In a list read with no gap between timestamps, the next word's
  opening `s` or `f` sounds before its timestamp, and a cut there left that sound at the
  end of the earlier word.
- No code change is needed to upgrade; cuts and detected pauses can move.

## 0.20.0

### Fixed
- `widened` counts the distance an edge would move in samples before it holds it to
  `least_widening`. Counted in seconds, an edge exactly 30 ms away could come out a hair
  short of it and stay, and which way it fell depended on the float.

## 0.19.0

### Changed
- `widened` leaves an edge on its mark when it would move by less than
  `least_widening` (30 ms), each edge judged on its own. Over six thousand trainer
  words, edges moved by a few milliseconds lost as many words to the recogniser as they
  won and sounded the same.

## 0.18.0

### Added
- `widened` gives each word the quiet on both sides of it. A start goes back through
  the quiet before the word and an end on through the quiet after it, stopping where the
  recording speaks again, at the middle of the gap to the neighbouring mark, at the ends
  of the recording, or at `hold_limit` from its own mark. A cut along these edges keeps
  the opening consonant a recogniser leaves outside its mark, so `crime` is no longer
  heard as `prime`.

## 0.17.0

### Fixed
- `heard` recovers speech omitted at the beginning of an overlapping piece, but only
  when that speech lies beyond the preceding piece's coverage. It asks the isolated head
  through its last pause and uses the existing short-trim retries for unstable empty
  answers.

## 0.16.0

### Fixed
- `joined` retains one distinct word that lies wholly in the gap before a shared seam
  run. It no longer loses a real word heard only by the coming piece, while words
  overlapping the agreement and repeated or partial edge words are still discarded.

## 0.15.2

### Fixed
- Unmatched words before a shared seam run are discarded again. Keeping them in 0.15.0
  preserved real words at isolated seams but preserved far more duplicated edge words
  across the 154-recording corpus.

## 0.15.1

### Fixed
- A non-empty answer is no longer asked again merely because speech precedes its first
  word. The 0.15.0 recovery did not recover the measured missing beginnings and changed
  104 of 154 server readings and 139 of 154 Apple readings for the worse.

## 0.15.0

### Fixed
- `joined` retains words that only the coming piece heard before the shared seam run.
  They used to be discarded together with the duplicate run.

## 0.14.0

### Fixed
- `heard` recovers a non-empty answer when quiet follows its last word and speech then
  resumes in the same piece. It asks again from two seconds before that word and joins
  the answer only at shared normalised words; without an agreement it keeps the original
  answer.
- Pieces that had no shared audio now overlap by up to two seconds, whether the cut itself
  fell on a pause or on the length limit. A seam that already had a pause-based overlap
  is unchanged.

## 0.13.1

- The distribution and module now both report the release version. The stale
  distribution version could make pip retain older code when installing a newer Git
  tag into an existing environment.

## 0.13.0

### Added
- A work-level equivalence may join up to six printed or recognised words. Longer joins are impossible unless the caller explicitly vouches for the complete normalised phrase; similarity alone keeps the old two-word limit.

## 0.12.1

### Fixed
- The count in the note about seams that share no ground. It said ten readings of 154 were cut that way and every one of them gained a word; counted rather than guessed, 57 seams of 631 meet edge to edge, in 51 of the readings, and ten of those visibly gain a word. And the floor that was measured lowered every seam under it, 223 of the 631, rather than only the 57 that need it, so what is disproved is that floor and not the idea.

## 0.12.0

`least_overlap`, which 0.11.0 added, is gone again. It was measured and cost more than it saved; use 0.10.0 or this, not 0.11.0.

### Removed
- `least_overlap` from `rules.yaml` and `Rules`, and the floor it put under the overlap between two pieces. Two pieces can again meet edge to edge where no pause offers itself to begin the next at.

  What the floor was for is real: pieces that meet exactly share no ground, the join has nothing to settle them by, and a word invented at the edge of one of them stands. Of 631 seams over 154 readings, 57 are cut that way, in 51 of the readings, and ten of those visibly gain a word on the side that pads its input to a fixed length.

  What it cost is larger, and the floor measured was the wrong one: it lowered the start of every seam under it, 223 of the 631, to mend 57. Moving the start of a piece changes the length of what the model is asked, and this model answers a different length with different words: between two of the three sides, 222 differences with no floor, 225 at two seconds, 248 at half a second. A floor that applies only where the overlap is nothing has not been measured.

## 0.11.0

`cuts` never hands back two pieces that meet edge to edge. Nothing you call changes; where the pieces fall does. **Measured worse than 0.10.0 and undone in 0.12.0.**

### Changed
- The next piece begins one pause earlier than the last ended, as before, and now never less than `least_overlap` earlier. Where no pause offered itself the two pieces met exactly, shared no ground at all, and the join had nothing to settle them by — a recogniser invents a word while it is hearing the last of what it was given, and with nothing in common there was nothing to catch it against. Measured over 154 readings, ten of them were cut that way and every one of those gained a word on the side that pads its input to a fixed length; with the floor the invented word is gone from all ten and two of the readings come back word for word alike with the other side.
- Beginning the next piece earlier can leave more than a piece still to ask, and then there is one more piece than there would have been. The last of them is mostly ground already covered, which the join takes off.

## 0.10.0

Nothing you call has to change. If you turn a recogniser's tokens into words yourself, that is now a call.

### Added
- `spoken` gathers a recogniser's tokens into the words they spell. A recogniser answers in tokens, not in words — `be`, `aut`, `y's` — and where one word ends is the model's convention rather than the caller's. Written out by each side, one returns `beauty's` where another returns `beautys` and a third splits the word in two, and the three readings cannot be held against each other however alike they heard the sound. A token opening with the sentencepiece mark, a space or `|` opens a word; each word is timed from the token it opens with to the one it closes with; marks at either end of a word are the model's punctuation and are left off, while marks inside it stay.

## 0.9.0

`joined` drops the second copy of a seam word by the text alone. Nothing you call changes; what comes back does, and `same_moment` is gone from `rules.yaml`.

### Changed
- The overlap is settled by the longest run the two pieces say alike inside it: everything the coming piece says up to the end of that run comes off. Before, a word was a second copy if it was marked within `same_moment` of one already kept and spelled the same. The clock is the one thing two builds of one model do not share: measured on a sonnet, the same word came back 0.20 s apart in two pieces of one recording, just outside the bar, and a different runtime puts it somewhere else again. So one build kept the word twice and another kept it once, from the same recording and the same cut. The words agree where the marks do not.
- The run is looked for anywhere inside the overlap rather than at its edges, because a recogniser drops or invents a word at the edge of what it was given: one piece ended `...by time decease we` where the other heard no `we` at all, and a run pinned to the edges finds nothing and leaves the whole overlap said twice. A run of a single word counts only when it is the whole of what the coming piece says in the overlap.
- Past the run the coming piece is believed and the piece before it is not: they cover the same seconds there, and the one that goes on past them heard them with what follows while the other was hearing the last of what it was given. So a word invented at the edge of a piece now goes rather than standing in the reading.
- A word the reading genuinely says twice at a seam is still kept twice, and pieces that disagree about the overlap still keep what each of them said.

### Removed
- `same_moment` from `rules.yaml` and `Rules`. Nothing reads it now, and a number left behind reads as one the code obeys.

## 0.8.0

Nothing you call has to change. If you hand a piece of a recording to a speech recogniser, there is a new call to hand it over through.

### Added
- `heard` asks the recogniser through you, and asks again with less of the tail while nothing comes back. Parakeet answers some pieces of ordinary speech with no words at all, and whether it does turns on where the piece starts and how long it is together rather than on the speech in it: the mel statistics are taken over the piece, so its length moves them, and past some edge the decoder predicts blank at every frame. The lengths to take off and the order to try them are `ask_again_trims` in `rules.yaml`, and `shortest_worth_asking_again` is the length below which nothing heard is simply an answer. What comes back this way is missing whatever was said in the trimmed tail, which the overlap with the next piece covers.

## 0.7.0

Nothing you call has to change. If you cut a recording with `cuts` and stitched the answers back together yourself, that part is now a call.

### Added
- `joined` turns what each piece came back with into one reading, placed in the seconds of the whole recording. The pieces overlap, so a word at a seam arrives twice, and the second copy goes by time and text together, on `same_moment` in `rules.yaml`: how close two marks of one word have to be for the overlap to have said it once. Left to each caller, this is where two sides that cut a reading identically still end up with different transcripts.
- A piece the recogniser had nothing to say about adds nothing, which is an answer rather than a fault. A transcript missing for a piece, or one too many, raises `UnevenPiecesError` rather than being paired off until the shorter of the two runs out: every word after the missing one would be placed at the wrong moment, and the reading would come back looking whole.

## 0.6.0

Nothing you call has to change. There is a new call for anyone who hands a long recording to a speech recogniser.

### Added
- `cuts` says where to cut a recording into the pieces a recogniser is asked one at a time, and `pauses` says where it is quiet long enough to cut. A recogniser handed a long reading cuts it into windows of its own, and every runtime cuts differently: one took fifteen-second windows and dropped the last line of a forty-second reading, while another was handed the same reading whole. Cut it here first and every side is asked the same question.
- Four numbers in `rules.yaml` decide it: how long a piece may be, the earliest it may end, how long quiet has to last to count as a pause, and how close two marks of one word have to be for the overlap to say it once.
- An API reference, generated on every push and linked from the README.

### Fixed
- The version the package reports is the version it is released under. It said 0.3.0 while the package was 0.5.0, so anyone asking the library which version they had was told the wrong one.

### Notes
- A reading with hardly any silence in it is cut on length alone. Quiet is measured against the quietest tenth of the recording itself, so where that tenth is already speech, no pause stands out from it.

## 0.5.0

Nothing you call has to change, and one dependency goes away.

### Changed
- Where a word is cut into letters is now decided by the rules this library shares rather than by the `regex` module, and `regex` is no longer a dependency. Every platform answers that question differently and at a different vintage, which is not something a library whose three ports must read one word can leave to whoever is running it. The marks that join one consonant to the next are named in `rules.yaml`, and the letters of eleven writing systems are pinned letter by letter in the cases.
- A sigma ending a Greek word is written its own way. Python already did this; the library this one is a port of did not, so the two disagreed about whether a Greek word had been read at all.

### Removed
- `regex`. `pip install` pulls one package fewer.

## 0.4.0

Nothing you call has to change. A token that is only a mark now normalises to nothing, so what comes back changes where such a token appears.

### Fixed
- A mark that is only ever written above or beside a letter is no longer a word in its own right, matching what this library documents a stray mark to do: it is passed over rather than joined onto the word beside it, which used to take that word's stretch of the recording with it. A mark attached to its letter is unaffected.
- The test that holds the shared files against the library this one is a port of no longer skips itself. It used to compare against a checkout beside this one, which on a build server never exists, so the check passed without running; it now reads those files from that repository and fails without a network, as any test wanting an absent resource should.

### Added
- There is now a Kotlin port as well, and the shared cases pin where a language's letters are cut apart: a word carrying a zero-width joiner and a word carrying a spacing mark each have a case of their own.

## 0.3.0

Nothing you call has to change. What comes back changes wherever accents are involved, on either side — see Fixed.

### Added
- `align` takes the optional `equivalent` that `pair` already had: a function called with the written word, the heard word, and the written word before it — `None` at the start of the text — answering `True` when those two are the same word however unlike they are spelled. Left out, nothing is vouched for and likeness alone decides, as before. Homophones are why it now reaches the times and not only the pairing: read aloud, `queue` comes back written `cue` and `rustle` comes back `Russell`, and without a word for it the written word is passed over and its time shared out among its neighbours.

### Fixed
- Deciding whether two spellings are the same word ignores the accents of the Latin alphabet and nothing else. It used to ignore every combining mark Unicode knows, which reached far past the alphabet that was meant for: `мой` matched `мои`, and Japanese and Devanagari words differing only by a mark matched each other. Those no longer match, and the times such words were given move. Letters carrying a stroke rather than an accent, `ł` and `đ` among them, are folded to their plain letter as before.
- Two spellings are compared by the letters a reader sees rather than by the characters Unicode stores: `é` written as one character and `é` written as `e` followed by an accent now count as one letter apiece, where they used to differ twice over. A pair that used to fall short of `threshold`, the bar for being the same word, can now clear it — in Latin text as much as anywhere else.

## 0.2.0

First release of this library in Python. Nothing to migrate from.

It answers the same question, and to the same cases, as the Swift library it was written from: the two read one set of tuned numbers and one set of cases, so they cannot quietly come to disagree. The version starts at 0.2.0 rather than 0.1.0 because those numbers and cases are shared, and a shared change moves both libraries to the same version in the same release.

### Added

Three calls, for the case where you already hold the text that was read aloud.

- `align` takes the words of that text, the words a speech recogniser returned with the start and end it heard each at, and the length of the recording. It returns one start and one end per word of your text, in seconds, in reading order. A recording nothing was heard in returns nothing rather than a span per word.
- `pair` answers the same question without times: which written word came back as which heard word. Its `threshold` is how alike two words must be to count as the same word; its optional `equivalent` lets you vouch for a pair a particular recogniser always gets wrong, such as `heir` heard as `air`.
- `held` is the one call that needs the recording. A recogniser marks where a word stops being audible, not where the voice has finished with it, so a passage played to the mark stops a hair short of itself; this carries each mark into the quiet behind it, and never into the word that follows.

Plus `EnglishSyllableWeighting` and `EvenWeighting`, which decide how the recording is shared out among words the recogniser did not return at all, so that a long word does not get the same slice of a pause as `a`.

The alignment tolerates what recognisers do to a text they were not given: a misspelt word keeps its own time, a word written without its diacritics is still the word, a word boundary put in the wrong place is matched across both words at once, a hyphenated compound heard as three words is timed across all three, two written words heard as one share the stretch between them, and a word nobody said is passed over instead of being pushed onto a written word.

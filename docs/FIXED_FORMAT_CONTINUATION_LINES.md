# Fixed-format COBOL: continuation-line support for string literals (Stage 43, `mmim-gen-v25`)

## 1. Summary

`SourceNormalizer.normalize_preserving_positions` (Stage 30, see
`docs/FIXED_FORMAT_NORMALIZATION.md`) left a `-` in column 7 untouched and explicitly
disclaimed continuation-line handling as its own responsibility. That meant any fixed-format
COBOL that split a nonnumeric literal across two lines using the standard ANSI/IBM
continuation convention — `-` in column 7 of the next line, resuming the literal at the
first matching quote in that line's Area A/B — failed with a loud
`LexerError: unterminated string literal`, the moment `CobolLexer._read_string` reached the
line break still inside the quotes.

`CobolLexer._read_string` now calls `CobolLexer._try_resume_continued_string` at exactly
that failure point. It looks for a `-` in column 7 of the next line; if found, it requires
the first non-blank character in that line's Area A/B to be a quote matching the literal's
own delimiter, consumes that quote as a resumption marker (never part of the value), and lets
the caller's existing read loop continue appending characters — now from the continuation
line — directly onto the literal, with no space or newline inserted at the splice point.
Chained continuations (a continuation line that is itself too long) work with no extra code:
the same check re-fires the next time the read loop hits a line break.

## 2. Baseline (before this stage)

* Full suite: unaffected by this change elsewhere (see §6); the specific behavior being
  replaced is `docs/FIXED_FORMAT_NORMALIZATION.md` §2's own baseline row:

  | input | result before |
  |---|---|
  | literal continuation (`-` in column 7) | `LexerError: unterminated string literal` |

* 45-source training corpus and 17-source held-out evaluation corpus: **zero** sources
  contain a `-` in column 7 anywhere (grep-confirmed directly; see
  `test_no_corpus_source_has_a_continuation_line` in
  `tests/parser/test_stage43_continuation_lines.py`). This feature has no real-corpus example
  to validate against; it is implemented from the standard fixed-format grammar rule instead,
  the same category of decision as the unevidenced `COMPUTATIONAL*` USAGE aliases (task
  #stage41).

## 3. Root cause / design decision: normalization layer vs. lexer layer

Two layers could plausibly own this:

* **Normalization layer** (`SourceNormalizer.normalize_preserving_positions`). This stage
  already owns every other column-7 rule (`*`/`/` comment, `D` debug) and is explicitly the
  layer responsible for column-position semantics. A normalization-layer fix would have to
  *splice* the continuation line's content into the position where the previous line's
  literal continues — but splicing necessarily means either moving characters (which this
  stage's entire design forbids: "blank, never delete or shift", the exact contract that
  keeps every token's line/column/offset equal to the original source) or producing a
  second, synthetic copy of the source for the lexer to consume while keeping the original
  for diagnostics — a second coordinate system this stage does not have and should not grow,
  since it is meant to be reusable by any lexer consumer without their needing to track two
  texts.
* **Lexer layer** (`CobolLexer`/`CharacterScanner`). The lexer already walks the character
  stream with full position tracking and already treats `\n`/`\r` as ordinary token
  separators for everything except a literal in progress (ordinary statement text already
  reads straight across a line break with no special handling — see the lexer module's own
  "Non-responsibilities" section). The only place a line break is actually fatal is inside
  `_read_string`'s read loop, at the instant it hits one while still unclosed. That is a
  single, well-defined decision point: *is this an error, or is there a valid continuation to
  resume from here?*

The lexer layer was chosen. It requires no new data structure, touches nothing but the one
place a line break was already special-cased (the literal-scanning loop), and needs no second
source buffer: the scanner is simply told to keep consuming from the next line's content
instead of raising. It also composes for free with chained continuations, since the same
check re-fires at the next line break with no additional state. The normalization layer was
therefore correctly left alone: `normalize_preserving_positions` continues to leave column 7's
`-` exactly where it is (it already preserves it faithfully; it was never deleting or moving
it), and the lexer is given the chance to use it. This is exactly what Stage 30's own docstring
anticipated: `SourceNormalizer`'s "Non-responsibilities" section already named this handoff
("splicing a continued literal onto the one it continues is `CobolLexer`'s job"), and
`CobolLexer`'s own module docstring documents the same split from its side.

Token position for a continued literal: the token's `Position` is the position where the
literal **opened** (the opening quote on the first line) — unchanged from how every other
multi-character token in this lexer already reports a single start position regardless of how
many characters it spans. No new position representation was introduced; a token spanning two
source lines is not a new case structurally, only a longer one. (Confirmed directly:
`test_spliced_token_keeps_its_start_position`.)

## 4. Behavior

In `CobolLexer._read_string`, when the current line ends (`\n`/`\r`/`\r\n`) with the literal
still open:

1. `_try_resume_continued_string` consumes the line terminator and checks that the next line
   is long enough to have a column 7 at all (columns 1-6 must exist, unchecked for content —
   only checked that they are not themselves the end of the line or of the source).
2. If column 7 (index 6) of that line is not `-`, there is no continuation: the caller raises
   `LexerError("unterminated string literal")`, pointing at the literal's **opening** position
   — unchanged from the pre-existing behavior for a line with no column-7 structure at all.
3. If it is `-`, columns 1-7 (six sequence-area characters plus the indicator) are consumed,
   then leading blanks in Area A/B are skipped looking for the resumption quote. The quote may
   sit anywhere in Area A/B, not only immediately after column 7.
4. The first non-blank character found must be the literal's own delimiter (`'` matches `'`
   only; `"` matches `"` only). If it is not — missing entirely, or the wrong quote character —
   nothing is guessed: `_try_resume_continued_string` returns `False` and the caller raises the
   same `LexerError` as if no continuation line existed.
5. If it matches, that quote is consumed (it is a resumption marker, never part of the
   literal's value) and the scanner is left positioned at the first character of the
   continuation's content. `_read_string`'s own loop resumes from there, appending characters
   directly onto the literal with no space or newline inserted at the splice point, until it
   finds the closing quote (possibly triggering another continuation, if that line is itself
   too long) or runs out of input (another `LexerError`).

Only alphanumeric (quoted) literal continuation is handled, which is the well-specified,
common case described in the ANSI/IBM fixed-format rule. Out of scope, same as the original
Stage 30 scoping discipline:

* Numeric-literal continuation and COBOL-word/identifier continuation across a line break —
  rarer constructs with no corpus evidence and no established need; ordinary statement text
  never required continuation-line support to begin with, since the lexer already reads words
  and numbers straight across an unmarked line break.
* PICTURE character-string continuation — a separate, rarer, unevidenced case.
* The `>>SOURCE FREE|FIXED` compiler directive — a separate, deliberately untouched roadmap
  item (task #stage44, already implemented independently; not modified by this stage).
* COBOL's doubled-quote literal-escaping rule (`'IT''S'` meaning `IT'S`) — a pre-existing gap
  in this lexer, present and unaffected either way before and after this stage.

This assumes the source reached the lexer through
`SourceNormalizer.normalize_preserving_positions` (the analysis pipeline's own normalizer),
which keeps column 7 at column 7 rather than shifting it, exactly as Stage 30 built it. No
source-format flag is threaded into `CobolLexer.tokenize` to gate this check: it is only ever
consulted at a line break inside an *already-unterminated* literal, a case that previously
raised `LexerError` unconditionally, so there is no previously-working input this logic could
newly misinterpret — it can only turn a guaranteed failure into either a correctly spliced
literal or a more specific failure.

## 5. Tests

`tests/parser/test_stage43_continuation_lines.py` (new, 16):

* **Real-pipeline splicing** (`TestLiteralSplicing`, 6): single continuation with a
  single-quoted literal; single continuation with a double-quoted literal; chained
  three-line continuation; resumption quote preceded by extra leading blanks in Area A/B;
  no stray space or newline at the splice point (verified with fragments that would visibly
  show one); the spliced literal's generated Java source actually compiles with `javac` and
  runs with `java`, producing the exact concatenated string at runtime.
* **Malformed continuation still fails, nothing is guessed** (`TestMalformedContinuationStillFails`,
  6): no continuation line at all (unchanged pre-existing behavior); continuation line present
  but its first non-blank character is not a quote; continuation line present but the quote
  type doesn't match the literal's delimiter; a next line too short to even reach column 7 (no
  crash — falls through to the ordinary unterminated error); a blank next line; unterminated
  literal at true EOF with no next line to check at all.
* **Direct lexer-level checks** (`TestLexerLevel`, 3): every pre-existing unterminated-string
  case from `test_lexer.py`/`test_lexer_regression.py` has no column-7 structure and is
  confirmed unaffected directly (not only via the full suite still passing); the spliced
  token's lexeme is checked directly against pre-normalized, column-7-at-index-6 text; the
  spliced token's `Position` is the literal's opening position regardless of line span.
* **Corpus evidence check** (1): confirms directly that zero sources in either the 45-source
  training corpus or the 17-source held-out evaluation corpus contain a `-` in column 7
  anywhere — this feature's correctness rests entirely on the synthetic tests above, not on
  corpus regression coverage.

All 16 pass:

```
tests/parser/test_stage43_continuation_lines.py ................ [100%]
16 passed
```

No existing test asserted the old `LexerError` behavior for a continuation line specifically
(only for genuinely unterminated literals with no `-` on the next line, which still errors and
remains pinned by `TestMalformedContinuationStillFails::test_no_continuation_line_follows`
and the unaffected tests in `test_lexer.py`/`test_lexer_regression.py`). Nothing needed to be
converted from "expects the old error" to "expects success."

## 6. Corpus impact

Zero. No source in the 45-file training corpus or the 17-file held-out evaluation corpus
contains a `-` in column 7 (§2, §5). AST, IR, CFG, dependencies, business rules, generated
Java, syntax diagnostics, and `javac` results for all 62 sources are therefore byte-identical
before and after this stage — there is no line break for `_try_resume_continued_string` to
ever be invoked against in this corpus, so the new code path is simply never taken on any of
it. `black`, `ruff check`, `mypy app`, and the full `pytest` suite all pass with no file
outside `app/parser/lexer/lexer.py`,
`tests/parser/test_stage43_continuation_lines.py`, this document, and the two doc references
listed in §7 touched.

## 7. Documentation updated

* `docs/FIXED_FORMAT_NORMALIZATION.md` §9 ("Remaining gaps"): point 1 ("Continuation lines
  (`-` in column 7) are unsupported") now says continuation lines are implemented and points
  here.
* `README.md`: the `🚧 Continuation lines (-in column 7) are not supported` roadmap bullet
  under Phase 4 is now `✅`; the "Fixed-format COBOL" bullet under Known Limitations no longer
  lists continuation lines among what is not covered.

## 8. Remaining gaps (deliberately not addressed)

* Numeric-literal continuation and identifier/word continuation across a line break are not
  handled — no corpus evidence, no established need, and ordinary (non-literal) statement text
  never required continuation support to begin with.
* PICTURE character-string continuation is not handled — a separate, rarer, unevidenced case.
* COBOL's doubled-quote literal-escaping rule (`'IT''S'` meaning `IT'S`) remains unimplemented,
  unaffected by this stage either way.
* The `>>SOURCE FREE|FIXED` directive is unaffected and untouched by this stage (it is a
  separate, already-completed task, #stage44).
* Every other gap listed in `docs/FIXED_FORMAT_NORMALIZATION.md` §9 (files with fewer than
  5 non-empty lines, `app/compiler.py` not routed through `prepare_source`, tabs, alphanumeric
  sequence areas, COPY/REPLACE/JCL) is unchanged by this stage.

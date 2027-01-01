"""Evidence: items read from the sandbox, checked against the files by
GitGrit's own verifier (``app.domain.evidence``)."""
from django.test import SimpleTestCase

from app.domain.evidence import (
    EvidenceItem,
    EvidenceKind,
    EvidenceLimits,
    EvidenceStanding,
    EvidenceSummary,
    EvidenceVerifier,
    FileList,
    InvalidEvidence,
    PathScope,
    QuoteText,
    SourceUnreadable,
    Supports,
    TextSpan,
    VerificationState as State,
)

DOCKERFILE = "FROM node:latest AS build\nWORKDIR /app\nCOPY . .\r\nRUN npm ci   \n\nFROM nginx:1.27-alpine\n"


class FakeSource:
    def __init__(self, files: dict, unreadable=()):
        self._files = files
        self._unreadable = set(unreadable)

    def files(self):
        return list(self._files)

    def read(self, path):
        if path in self._unreadable:
            raise SourceUnreadable(f"{path} is binary.")
        return self._files.get(path)


def quote(path="Dockerfile", text="FROM node:latest", start=1, end=None, supports="fail", columns=(None, None)):
    return EvidenceItem.from_dict(
        {"kind": "quote", "path": path, "quote": text, "start_line": start, "end_line": end, "supports": supports,
         "start_column": columns[0], "end_column": columns[1]}
    )


def verifier(files=None, **kwargs):
    files = {"Dockerfile": DOCKERFILE, "README.md": "# hi\n"} if files is None else files
    return EvidenceVerifier({PathScope.PROJECT: FakeSource(files, **kwargs)})


class EvidenceItemParsingTests(SimpleTestCase):
    def test_reads_a_quote(self):
        item = quote(path="./src//app.py", text="x = 1", start=3, end=4)
        self.assertEqual(item.kind, EvidenceKind.QUOTE)
        self.assertEqual(item.path, "src/app.py")
        self.assertEqual((item.start_line, item.end_line), (3, 4))
        self.assertEqual(item.lines_label, "L3-L4")

    def test_one_line_quote_ends_where_it_starts(self):
        self.assertEqual(quote(start=5).end_line, 5)
        self.assertEqual(quote(start=5).lines_label, "L5")

    def test_refuses_malformed_items(self):
        bad = [
            "not a dict",
            {"kind": "rumour", "path": "a", "supports": "fail"},
            {"kind": "quote", "path": "a", "quote": "x", "supports": "maybe"},
            {"kind": "quote", "path": "", "quote": "x", "supports": "fail"},
            {"kind": "quote", "path": "../etc/passwd", "quote": "x", "supports": "fail"},
            {"kind": "quote", "path": "a", "quote": "   ", "supports": "fail"},
            {"kind": "quote", "path": "*.py", "quote": "x", "supports": "fail"},
            {"kind": "quote", "path": "a", "quote": "x", "start_line": 0, "supports": "fail"},
            {"kind": "quote", "path": "a", "quote": "x", "start_line": 5, "end_line": 2, "supports": "fail"},
            {"kind": "quote", "path": "a", "quote": "x", "start_line": "five", "supports": "fail"},
        ]
        for raw in bad:
            with self.assertRaises(InvalidEvidence, msg=raw):
                EvidenceItem.from_dict(raw)

    def test_caps_text_and_span(self):
        limits = EvidenceLimits(max_quote_chars=5, max_claim_chars=3, max_span_lines=2)
        item = EvidenceItem.from_dict(
            {"kind": "quote", "path": "a", "quote": "abcdefgh", "claim": "long claim", "supports": "pass"}, limits
        )
        self.assertEqual((item.quote, item.claim), ("abcde", "lon"))
        with self.assertRaises(InvalidEvidence):
            EvidenceItem.from_dict(
                {"kind": "quote", "path": "a", "quote": "x", "start_line": 1, "end_line": 3, "supports": "pass"}, limits
            )

    def test_presence_items_drop_quote_and_lines(self):
        item = EvidenceItem.from_dict(
            {"kind": "file_absent", "path": "LICENSE*", "quote": "x", "start_line": 1, "supports": "fail"}
        )
        self.assertEqual((item.quote, item.start_line), ("", None))
        self.assertTrue(item.is_glob)

    def test_round_trips(self):
        item = quote(start=2, end=3)
        self.assertEqual(EvidenceItem.from_dict(item.to_dict()), item)


class QuoteTextTests(SimpleTestCase):
    def test_ignores_line_endings_and_trailing_spaces(self):
        self.assertTrue(QuoteText.of("COPY . .\nRUN npm ci").found_in(QuoteText.of("COPY . .\r\nRUN npm ci   ")))

    def test_indentation_counts(self):
        self.assertFalse(QuoteText.of("a\n  b").found_in(QuoteText.of("a\nb")))

    def test_one_line_quote_may_be_part_of_a_line(self):
        self.assertTrue(QuoteText.of("node:latest").found_in(QuoteText.of("FROM node:latest AS build")))

    def test_locates_a_multi_line_quote(self):
        self.assertEqual(QuoteText.of("WORKDIR /app\nCOPY . .").locate(DOCKERFILE), (2, 3))
        self.assertIsNone(QuoteText.of("WORKDIR /srv").locate(DOCKERFILE))


class QuoteVerificationTests(SimpleTestCase):
    def test_verified_when_the_lines_say_it(self):
        result = verifier().verify(quote(text="node:latest", start=1))
        self.assertEqual(result.state, State.VERIFIED)
        self.assertEqual(result.observed, "FROM node:latest AS build")
        self.assertEqual((result.observed_start_line, result.observed_end_line), (1, 1))
        self.assertEqual(len(result.content_sha256), 64)

    def test_verified_across_lines_with_windows_endings(self):
        result = verifier().verify(quote(text="COPY . .\nRUN npm ci", start=3, end=4))
        self.assertEqual(result.state, State.VERIFIED)

    def test_mismatch_when_the_quote_sits_on_other_lines(self):
        result = verifier().verify(quote(text="FROM nginx:1.27-alpine", start=2))
        self.assertEqual(result.state, State.MISMATCH)
        self.assertIn("6:1-6:23", result.note)
        self.assertEqual(result.observed, "WORKDIR /app")  # what line 2 really says

    def test_mismatch_when_the_quote_is_invented(self):
        result = verifier().verify(quote(text="FROM python:latest", start=1))
        self.assertEqual(result.state, State.MISMATCH)
        self.assertIn("nowhere", result.note)
        self.assertEqual(result.observed, "FROM node:latest AS build")

    def test_mismatch_when_the_lines_run_past_the_end(self):
        result = verifier().verify(quote(text="FROM node:latest", start=40))
        self.assertEqual(result.state, State.MISMATCH)
        self.assertIn("only", result.note)

    def test_mismatch_when_the_file_does_not_exist(self):
        result = verifier().verify(quote(path="Containerfile"))
        self.assertEqual(result.state, State.MISMATCH)

    def test_a_quote_without_lines_is_located(self):
        result = verifier().verify(quote(text="WORKDIR /app", start=None))
        self.assertEqual(result.state, State.VERIFIED)
        self.assertEqual(result.observed_start_line, 2)

    def test_unreadable_file_is_unverifiable_not_false(self):
        result = verifier(unreadable={"Dockerfile"}).verify(quote())
        self.assertEqual(result.state, State.UNVERIFIABLE)

    def test_repository_scope_without_a_repository_source_is_unverifiable(self):
        item = EvidenceItem.from_dict(
            {"kind": "file_present", "path": "uv.lock", "scope": "repository", "supports": "pass"}
        )
        self.assertEqual(verifier().verify(item).state, State.UNVERIFIABLE)


class PresenceVerificationTests(SimpleTestCase):
    def item(self, kind, path):
        return EvidenceItem.from_dict({"kind": kind, "path": path, "supports": "pass"})

    def test_present_file(self):
        self.assertEqual(verifier().verify(self.item("file_present", "README.md")).state, State.VERIFIED)
        self.assertEqual(verifier().verify(self.item("file_present", "LICENSE")).state, State.MISMATCH)

    def test_present_glob_records_matches(self):
        result = verifier().verify(self.item("file_present", "README*"))
        self.assertEqual(result.state, State.VERIFIED)
        self.assertEqual(result.observed, "README.md")

    def test_absent_file(self):
        self.assertEqual(verifier().verify(self.item("file_absent", "LICENSE*")).state, State.VERIFIED)
        absent = verifier().verify(self.item("file_absent", "*.md"))
        self.assertEqual(absent.state, State.MISMATCH)
        self.assertEqual(absent.observed, "README.md")


class FileListTests(SimpleTestCase):
    def test_a_capped_list_still_counts_and_hashes_every_file(self):
        files = FileList.of(["b", "c", "a"], most=2)
        self.assertEqual((files.paths, files.total), (("a", "b"), 3))
        self.assertEqual(files.sha256, FileList.of(["c", "a", "b"], most=3).sha256)
        self.assertNotEqual(files.sha256, FileList.of(["a", "b"], most=2).sha256)

    def absent(self, path):
        item = EvidenceItem.from_dict({"kind": "file_absent", "path": path, "supports": "fail"})
        return verifier().verify(item).file_list

    def test_only_a_verified_absence_carries_it(self):
        self.assertIsNotNone(self.absent("LICENSE*"))
        self.assertIsNone(self.absent("*.md"))


class EvidenceStandingTests(SimpleTestCase):
    def test_standing(self):
        cases = {
            (): EvidenceStanding.UNSUPPORTED,
            ("verified", "verified"): EvidenceStanding.VERIFIED,
            ("verified", "unverifiable"): EvidenceStanding.PARTIAL,
            ("verified", "mismatch", "unverifiable"): EvidenceStanding.CONTESTED,
            ("pending",): EvidenceStanding.PARTIAL,
        }
        for states, standing in cases.items():
            self.assertEqual(EvidenceSummary.of(states).standing, standing, states)

    def test_counts(self):
        summary = EvidenceSummary.of(["verified", "mismatch", "verified"])
        self.assertEqual((summary.total, summary.verified, summary.mismatched), (3, 2, 1))

    def test_supports_labels(self):
        self.assertEqual(Supports.PASS.label, "Supports pass")


class TextSpanTests(SimpleTestCase):
    def test_extracts_the_text_between_two_cursors(self):
        self.assertEqual(TextSpan(1, 6, 1, 17).extract(DOCKERFILE), "node:latest")
        self.assertEqual(TextSpan(2, 9, 3, 5).extract(DOCKERFILE), "/app\nCOPY")
        self.assertEqual(TextSpan(1, 1, 1, 26).extract(DOCKERFILE), "FROM node:latest AS build")

    def test_a_cursor_outside_the_file_reads_nothing(self):
        self.assertIsNone(TextSpan(1, 27, 1, 30).extract(DOCKERFILE))
        self.assertIsNone(TextSpan(99, 1, 99, 2).extract(DOCKERFILE))

    def test_finds_the_first_exact_span(self):
        self.assertEqual(TextSpan.find("node:latest", DOCKERFILE), TextSpan(1, 6, 1, 17))
        self.assertEqual(TextSpan.find("/app\nCOPY", DOCKERFILE), TextSpan(2, 9, 3, 5))
        self.assertEqual(TextSpan.find("FROM", DOCKERFILE, within=(5, 6)), TextSpan(6, 1, 6, 5))
        self.assertIsNone(TextSpan.find("yarn", DOCKERFILE))

    def test_label(self):
        self.assertEqual(TextSpan(1, 6, 1, 17).label, "1:6-1:17")


class CursorVerificationTests(SimpleTestCase):
    def test_columns_are_read_with_their_lines(self):
        item = quote(text="node:latest", columns=(6, 17))
        self.assertEqual(item.span, TextSpan(1, 6, 1, 17))
        self.assertEqual(EvidenceItem.from_dict(item.to_dict()), item)

    def test_refuses_half_or_backwards_spans(self):
        for columns in [(6, None), (6, 6), (9, 3)]:
            with self.assertRaises(InvalidEvidence, msg=columns):
                quote(text="x", columns=columns)
        with self.assertRaises(InvalidEvidence):
            EvidenceItem.from_dict({"kind": "quote", "path": "a", "quote": "x", "start_column": 1,
                                    "end_column": 2, "supports": "fail"})

    def test_verified_only_when_the_span_is_exactly_the_quote(self):
        result = verifier().verify(quote(text="node:latest", columns=(6, 17)))
        self.assertEqual(result.state, State.VERIFIED)
        self.assertEqual((result.observed_start_column, result.observed_end_column), (6, 17))

    def test_a_shifted_span_is_a_mismatch_that_says_where_the_text_is(self):
        result = verifier().verify(quote(text="node:latest", columns=(5, 16)))
        self.assertEqual(result.state, State.MISMATCH)
        self.assertIn("1:6-1:17", result.note)
        self.assertEqual((result.observed_start_column, result.observed_end_column), (5, 16))

    def test_a_cursor_past_the_line_is_a_mismatch(self):
        result = verifier().verify(quote(text="x", columns=(40, 41)))
        self.assertEqual(result.state, State.MISMATCH)
        self.assertIn("outside the file", result.note)

    def test_a_quote_on_lines_gets_its_exact_span(self):
        result = verifier().verify(quote(text="node:latest", start=1))
        self.assertEqual((result.observed_start_column, result.observed_end_column), (6, 17))

    def test_keeps_the_lines_around_a_quote_as_proof(self):
        result = verifier().verify(quote(text="RUN npm ci", start=4))
        self.assertEqual(result.context_start_line, 1)
        self.assertEqual(result.context.split("\n")[3], "RUN npm ci")
        self.assertEqual(len(result.context.split("\n")), 6)

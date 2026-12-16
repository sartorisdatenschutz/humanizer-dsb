import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import cli_output
import datenschutz_lint
import evidence_lint
import humanizer_audit
import text_scope


def kinds(text):
    return {item["kind"] for item in datenschutz_lint.lint(text)["findings"]}


def evidence(before, after):
    return {item["kind"]: item["severity"] for item in evidence_lint.lint(before, after)}


class DatenschutzLintTests(unittest.TestCase):
    def test_outdated_reference(self):
        self.assertIn("outdated_reference", kinds("Das regelt § 25 TTDSG."))
        self.assertIn("outdated_reference", kinds("Der EuGH erklärte das Privacy Shield für ungültig."))
        self.assertEqual(kinds("Das regelt § 25 TDDDG."), set())
        self.assertEqual(kinds("> Das regelt § 25 TTDSG."), set())

    def test_absolute_claims_but_not_their_denial(self):
        for text in (
            "Unser Tool ist 100 % DSGVO-konform.",
            "Die Vorlage ist garantiert rechtssicher.",
            "Wir bieten absolute Sicherheit.",
            "Das System ist vollständig datenschutzkonform.",
        ):
            with self.subTest(text=text):
                self.assertEqual(kinds(text), {"absolute_compliance_claim"})
        for text in (
            "Das System ist datenschutzkonform.",
            "Eine absolute Sicherheit gibt es nicht.",
            "Niemand sollte behaupten, das sei keine vollständig rechtssichere Lösung.",
            "Die Akte ist vollständig.",
        ):
            with self.subTest(text=text):
                self.assertEqual(kinds(text), set())

    def test_boilerplate_needs_two_different_phrases(self):
        serious = "Wir nehmen den Schutz Ihrer personenbezogenen Daten sehr ernst."
        self.assertEqual(kinds(serious), set())
        self.assertEqual(kinds(f"{serious} {serious}"), set())
        self.assertEqual(
            kinds(f"{serious} In Zeiten der Digitalisierung zählt das."), {"privacy_boilerplate_cluster"}
        )

    def test_legal_term_pair(self):
        self.assertEqual(kinds("Die Einwilligung ist freiwillig. Ohne Zustimmung geht es nicht."), {"legal_term_pair"})
        self.assertEqual(kinds("Die Einwilligung ist freiwillig."), set())

    def test_statutory_wording_is_clean(self):
        text = (
            "Der Verantwortliche trifft geeignete technische und organisatorische Maßnahmen, um ein dem "
            "Risiko angemessenes Schutzniveau zu gewährleisten (Art. 32 Abs. 1 DSGVO)."
        )
        self.assertEqual(kinds(text), set())

    def test_audit_reports_findings_without_raising_the_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "text.md"
            path.write_text("Das regelt das TTDSG.\n", encoding="utf-8")
            report = humanizer_audit.analyze_file(path, "sachlich")
        self.assertEqual(report["summary"]["counts"]["datenschutz"], 1)
        self.assertEqual(report["summary"]["preflight"]["score"], 0)
        finding = next(item for item in report["findings"] if item["source"] == "datenschutz")
        self.assertTrue(finding["advisory"])


class NormAnchorTests(unittest.TestCase):
    def test_changed_citations_block(self):
        cases = (
            ("Art. 6 Abs. 1 lit. f DSGVO", "Art. 6 Abs. 1 lit. a DSGVO"),
            ("Art. 5 Abs. 1 lit. a und b DSGVO", "Art. 5 Abs. 1 lit. a DSGVO"),
            ("Art. 37 ff. DSGVO", "Art. 37 DSGVO"),
            ("§ 26 Abs. 1 S. 1 BDSG", "§ 26 Abs. 1 BDSG"),
            ("§ 25 TDDDG", "§ 25 BDSG"),
            ("VI ZR 10/24", "IV ZR 10/24"),
            ("C-311/18", "T-311/18"),
        )
        for before, after in cases:
            with self.subTest(before=before):
                found = evidence(f"Das folgt aus {before}.", f"Das folgt aus {after}.")
                self.assertEqual(found.get("removed_paragraph"), "blocker")
                self.assertEqual(found.get("added_paragraph"), "blocker")

    def test_long_and_short_form_are_the_same_anchor(self):
        found = evidence(
            "Das folgt aus Artikel 6 Absatz 1 Buchstabe f der DS-GVO.", "Das folgt aus Art. 6 Abs. 1 lit. f DSGVO."
        )
        self.assertNotIn("removed_paragraph", found)
        self.assertNotIn("added_paragraph", found)

    def test_prose_after_a_subdivision_is_not_swallowed(self):
        anchors = evidence_lint.anchors("Siehe § 5 Absatz in der Anlage.")
        self.assertEqual(anchors["paragraph"], {"§ 5"})

    def test_softened_duties_warn(self):
        for before, after in (
            ("Sie muss die Verletzung melden.", "Sie sollte die Verletzung melden."),
            ("Sie meldet unverzüglich.", "Sie meldet zeitnah."),
            ("Sie darf die Daten nicht weitergeben.", "Sie gibt die Daten besser nicht weiter."),
        ):
            with self.subTest(before=before):
                self.assertEqual(evidence(before, after).get("obligation_weakened"), "warning")
        self.assertNotIn("obligation_weakened", evidence("Sie muss melden.", "Melden muss sie."))


class HardeningTests(unittest.TestCase):
    def test_executables_are_never_taken_from_the_current_directory(self):
        name = "humanizer-planted"
        previous = os.getcwd()
        with tempfile.TemporaryDirectory() as directory:
            planted = Path(directory) / (f"{name}.bat" if os.name == "nt" else name)
            planted.write_text("@echo off\n" if os.name == "nt" else "#!/bin/sh\n", encoding="utf-8")
            planted.chmod(0o755)
            os.chdir(directory)
            try:
                for path in ("", ".", os.pathsep.join(("", "."))):
                    with mock.patch.dict(os.environ, {"PATH": path}):
                        os.environ.pop("NoDefaultCurrentDirectoryInExePath", None)
                        self.assertIsNone(cli_output.find_executable(name))
                with mock.patch.dict(os.environ, {"PATH": directory}):
                    self.assertIsNotNone(cli_output.find_executable(name))
            finally:
                os.chdir(previous)

    def test_no_script_uses_the_unsafe_lookup(self):
        for path in (ROOT / "scripts").glob("*.py"):
            self.assertNotIn("shutil.which(", path.read_text(encoding="utf-8"), path.name)

    def test_protected_ranges_stay_fast_on_crafted_input(self):
        for text in ("1." * 30000, "<!--" * 20000):
            started = time.perf_counter()
            text_scope.protected_ranges(text)
            self.assertLess(time.perf_counter() - started, 5)

    def test_comment_and_mail_ranges_keep_their_meaning(self):
        text = "a <!-- x --> b <!-- y --> c info@example.org d <!-- offen"
        masked = text_scope.mask_text(text)
        self.assertEqual(masked.split(), ["a", "b", "c", "d", "<!--", "offen"])


if __name__ == "__main__":
    unittest.main()

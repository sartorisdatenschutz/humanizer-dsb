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


LEGAL_BEFORE = (
    "In der heutigen digitalen Welt ist der Umgang mit Datenpannen von entscheidender Bedeutung. Wir nehmen den "
    "Schutz Ihrer Daten sehr ernst. Es ist wichtig zu beachten, dass der Verantwortliche eine Verletzung des Schutzes "
    "personenbezogener Daten gemäß Art. 33 Abs. 1 S. 1 DSGVO unverzüglich und möglichst binnen 72 Stunden melden muss, "
    "es sei denn, dass die Verletzung voraussichtlich nicht zu einem Risiko führt.\n\n"
    "Darüber hinaus muss der Auftragsverarbeiter dem Verantwortlichen eine Verletzung nach Art. 33 Abs. 2 DSGVO "
    "unverzüglich melden. Darüber hinaus darf er weitere Auftragsverarbeiter nach Art. 28 Abs. 2 DSGVO nicht ohne "
    "Genehmigung einsetzen.\n\n"
    "Für Cookies ist nach § 25 Abs. 1 TTDSG in der Regel eine Einwilligung erforderlich. Das Urteil des EuGH "
    "(C-311/18) unterstreicht die Bedeutung von Drittlandtransfers.\n"
)
LEGAL_AFTER = (
    "Eine Verletzung des Schutzes personenbezogener Daten muss der Verantwortliche gemäß Art. 33 Abs. 1 S. 1 DSGVO "
    "unverzüglich und möglichst binnen 72 Stunden melden, es sei denn, dass die Verletzung voraussichtlich nicht zu "
    "einem Risiko führt.\n\n"
    "Der Auftragsverarbeiter muss dem Verantwortlichen eine Verletzung nach Art. 33 Abs. 2 DSGVO unverzüglich melden. "
    "Weitere Auftragsverarbeiter darf er nach Art. 28 Abs. 2 DSGVO nicht ohne Genehmigung einsetzen.\n\n"
    "Für Cookies ist nach § 25 Abs. 1 TTDSG in der Regel eine Einwilligung erforderlich. Das Urteil des EuGH "
    "(C-311/18) betrifft Drittlandtransfers.\n"
)


class LegalDriftTests(unittest.TestCase):
    """The 18 deliberate errors from the 1.0.0 field test; nine of them passed unnoticed."""

    def legal_kinds(self, before, after):
        return {
            kind
            for kind, severity in evidence(before, after).items()
            if severity != "info" and not kind.endswith("_proper_name")
        }

    def test_faithful_rewrite_is_silent(self):
        self.assertEqual(self.legal_kinds(LEGAL_BEFORE, LEGAL_AFTER), set())

    def test_each_deliberate_error_is_reported(self):
        exception = ", es sei denn, dass die Verletzung voraussichtlich nicht zu einem Risiko führt"
        cases = (
            ("Art. 33 Abs. 2 DSGVO", "Art. 33 Abs. 3 DSGVO", "removed_paragraph"),
            ("Abs. 1 S. 1 DSGVO", "Abs. 1 DSGVO", "removed_paragraph"),
            ("72 Stunden", "96 Stunden", "removed_number"),
            ("C-311/18", "C-131/18", "removed_paragraph"),
            ("25 Abs. 1 TTDSG", "25 Abs. 1 TDDDG", "removed_paragraph"),
            ("Der Auftragsverarbeiter muss", "Der Auftragsverarbeiter sollte", "obligation_weakened"),
            ("Der Auftragsverarbeiter muss", "Der Auftragsverarbeiter kann", "obligation_weakened"),
            ("DSGVO unverzüglich melden", "DSGVO zeitnah melden", "obligation_weakened"),
            ("Einwilligung erforderlich", "Einwilligung sinnvoll", "obligation_weakened"),
            ("nicht ohne Genehmigung", "ohne Genehmigung", "obligation_weakened"),
            (" in der Regel", "", "qualifier_removed"),
            ("in der Regel", "immer", "qualifier_added"),
            ("voraussichtlich ", "", "qualifier_removed"),
            ("möglichst ", "", "qualifier_removed"),
            (exception, "", "qualifier_removed"),
            ("Daten muss der Verantwortliche", "Daten muss der Auftragsverarbeiter", "legal_term_changed"),
            ("Einwilligung", "Zustimmung", "legal_term_changed"),
        )
        for old, new, expected in cases:
            with self.subTest(old=old, new=new):
                self.assertEqual(LEGAL_AFTER.count(old), 1)
                self.assertIn(expected, self.legal_kinds(LEGAL_BEFORE, LEGAL_AFTER.replace(old, new)))

    def test_second_text_covers_periods_options_and_word_forms(self):
        cases = (
            ("Die Frist beträgt einen Monat.", "Die Frist beträgt drei Monate.", "period_changed"),
            ("Sie kann verlängert werden.", "Sie wird verlängert.", "permission_changed"),
            ("Er hat Auskunft zu erteilen.", "Er kann Auskunft erteilen.", "permission_changed"),
            ("Die Daten werden gelöscht.", "Die Daten werden gesperrt.", "legal_term_changed"),
            ("Das Gericht ordnet es an.", "Die Aufsichtsbehörde ordnet es an.", "legal_term_changed"),
            ("Sie ist jederzeit widerruflich.", "Sie ist widerruflich.", "qualifier_removed"),
            ("Daten bleiben meist personenbezogen.", "Daten bleiben personenbezogen.", "qualifier_removed"),
        )
        for before, after, expected in cases:
            with self.subTest(before=before):
                self.assertIn(expected, self.legal_kinds(before, after))
        self.assertEqual(self.legal_kinds("Binnen eines Monats antworten.", "Antworten binnen einem Monat."), set())

    def reading_list(self, before, after):
        return " | ".join(evidence_lint.sentence_changes(before, after))

    def test_reading_list_names_changes_no_word_list_covers(self):
        for before, after, expected in (
            ("Bei hohem Risiko ist Art. 35 DSGVO zu prüfen.", "Bei Risiko ist Art. 35 DSGVO zu prüfen.", "-hohem"),
            ("Die DSK empfiehlt eine Abwägung.", "Die DSK verlangt eine Abwägung.", "-empfiehlt, +verlangt"),
            ("Name oder Adresse nach Art. 5 DSGVO.", "Name und Adresse nach Art. 5 DSGVO.", "-oder"),
            ("Das gilt nach Art. 5 DSGVO. Viele Firmen löschen.", "Das gilt nach Art. 5 DSGVO. Alle Firmen löschen.", "-Viele"),
            ("Die Pflicht gilt. Der Bericht fehlt.", "Die Pflicht gilt.", "kein entsprechender Satz"),
            ("Die Speicherung ist zulässig.", "Die Speicherung ist unzulässig.", "-zulässig, +unzulässig"),
            (
                "Der Auftragsverarbeiter informiert den Verantwortlichen.",
                "Der Verantwortliche informiert den Auftragsverarbeiter.",
                "Reihenfolge der Rollen",
            ),
        ):
            with self.subTest(before=before):
                self.assertIn(expected, self.reading_list(before, after))

    def test_reading_list_ignores_order_splits_and_plain_prose(self):
        self.assertEqual(
            self.reading_list("Nach Art. 5 DSGVO gilt Zweckbindung.", "Zweckbindung gilt nach Art. 5 DSGVO."), ""
        )
        self.assertEqual(
            self.reading_list(
                "Nach Art. 30 DSGVO führt die Stelle ein Verzeichnis und prüft es jährlich.",
                "Die Stelle führt nach Art. 30 DSGVO ein Verzeichnis. Sie prüft es jährlich.",
            ),
            "",
        )
        self.assertEqual(self.reading_list("Der Kaffee schmeckt gut.", "Der Tee schmeckt gut."), "")

    def test_long_documents_stay_fast(self):
        text = LEGAL_BEFORE * 60
        started = time.perf_counter()
        evidence_lint.lint(text, text.replace("Regel", "Praxis"))
        self.assertLess(time.perf_counter() - started, 8)

    def test_exchanged_citations_are_reported(self):
        swapped = LEGAL_AFTER.replace("Art. 33 Abs. 2", "@").replace("Art. 28 Abs. 2", "Art. 33 Abs. 2")
        self.assertIn("norm_moved", self.legal_kinds(LEGAL_BEFORE, swapped.replace("@", "Art. 28 Abs. 2")))

    def test_restructuring_does_not_look_like_a_moved_citation(self):
        before = (
            "Der Verantwortliche führt nach Art. 30 DSGVO ein Verzeichnis und benennt nach Art. 37 DSGVO einen "
            "Datenschutzbeauftragten. Betroffene erhalten nach Art. 15 DSGVO Auskunft über ihre Daten."
        )
        after = (
            "Betroffene erhalten nach Art. 15 DSGVO Auskunft über ihre Daten. Der Verantwortliche führt nach Art. 30 "
            "DSGVO ein Verzeichnis. Nach Art. 37 DSGVO benennt er einen Datenschutzbeauftragten."
        )
        self.assertEqual(self.legal_kinds(before, after), set())

    def test_rhetorical_negation_and_equivalent_qualifier_are_silent(self):
        self.assertEqual(
            self.legal_kinds("Das betrifft nicht nur Banken, sondern auch Praxen.", "Das betrifft Banken und Praxen."),
            set(),
        )
        self.assertEqual(self.legal_kinds("Das gilt in der Regel.", "Das gilt regelmäßig."), set())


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

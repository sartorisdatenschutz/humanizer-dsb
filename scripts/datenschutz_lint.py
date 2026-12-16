#!/usr/bin/env python3
"""Report privacy-specific wording that needs a human decision.

Every finding is a hint for review. The linter does not know the current legal
situation, does not judge legal correctness, and never rewrites text.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import text_scope
from cli_output import handle_cli_input_errors, print_json, read_user_text, require_file, resolve_exit_code


# Superseded names. A historical mention can be right, so the action is "check", not "replace".
OUTDATED_REFERENCES = {
    "TTDSG": re.compile(r"\bTTDSG\b"),
    "TMG": re.compile(r"\bTMG\b|\bTelemediengesetz\w*\b"),
    "Privacy Shield": re.compile(r"\bPrivacy[\s-]Shield\b", re.IGNORECASE),
    "Safe Harbor": re.compile(r"\bSafe[\s-]Harbou?r\b", re.IGNORECASE),
    "Richtlinie 95/46/EG": re.compile(r"\b95/46/EG\b"),
    "Standardvertragsklauseln 2010/87/EU": re.compile(r"\b2010/87/E[UG]\b"),
    "Auftragsdatenverarbeitung": re.compile(r"\bAuftragsdatenverarbeit\w*\b", re.IGNORECASE),
    "Verfahrensverzeichnis": re.compile(r"\bVerfahrensverzeichnis\w*\b", re.IGNORECASE),
}

_ABSOLUTE = (
    r"(?:100[\s-]*(?:%|Prozent)(?:ig\w*)?|hundertprozentig\w*|garantiert\w*|absolut\w*|vollständig\w*"
    r"|vollumfänglich\w*|komplett\w*|zu\s+100\s*(?:%|Prozent))"
)
ABSOLUTE_CLAIM_RE = re.compile(
    rf"\b{_ABSOLUTE}\s+(?:(?:DS-?GVO|datenschutz|rechts)[\s-]?(?:konform|sicher)\w*"
    r"|(?:Rechtss|Datens|S)icherheit\b|(?:DS-?GVO|Datenschutz)[\s-]?Konformität\b|abmahnsicher\w*)",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(r"\b(?:nicht|kein\w*|nie|niemals|weder)\b", re.IGNORECASE)
SENTENCE_EDGE_RE = re.compile(r"[.!?](?=\s)|\n")

BOILERPLATE = {
    "Schutz sehr ernst nehmen": re.compile(
        r"\bSchutz\s+(?:Ihrer|deiner|der|von)\s+(?:\w+\s+){0,2}Daten\s+(?:sehr\s+|besonders\s+)?ernst\b"
        r"|\bDatenschutz\s+(?:sehr\s+|besonders\s+)?ernst\b",
        re.IGNORECASE,
    ),
    "Zeiten der Digitalisierung": re.compile(
        r"\b(?:in\s+Zeiten|im\s+Zeitalter)\s+(?:der\s+|zunehmender\s+|fortschreitender\s+)(?:\w+\s+)?Digitalisierung\b",
        re.IGNORECASE,
    ),
    "Datenschutz immer wichtiger": re.compile(
        r"\bDatenschutz\s+(?:wird|gewinnt|rückt)\s+(?:\w+\s+){0,2}(?:wichtiger|Bedeutung|Fokus)\b", re.IGNORECASE
    ),
    "Datenschutz ist mehr als": re.compile(
        r"\bDatenschutz\s+ist\s+(?:weit\s+|viel\s+)?(?:mehr\s+als|kein\s+Selbstzweck|Chefsache|Vertrauenssache)\b",
        re.IGNORECASE,
    ),
    "Bußgeld-Drohkulisse": re.compile(
        r"\b(?:empfindliche|drastische|hohe|horrende|saftige|existenzbedrohende)\s+(?:Bußgelder|Geldbußen|Strafen)\b"
        r"|\bBußgelder\s+in\s+Millionenhöhe\b",
        re.IGNORECASE,
    ),
    "auf der sicheren Seite": re.compile(r"\bauf\s+der\s+sicheren\s+Seite\b", re.IGNORECASE),
    "Vertrauen stärken": re.compile(
        r"\bVertrauen\s+(?:Ihrer|der|deiner)\s+(?:Kunden|Kundinnen|Nutzer|Geschäftspartner)\w*\s+(?:\w+\s+){0,4}"
        r"(?:stärken|gewinnen|erhalten)\b",
        re.IGNORECASE,
    ),
    "Datenschutz-Dschungel": re.compile(r"\b(?:DSGVO|Datenschutz)-?(?:Dschungel|Labyrinth)\w*\b", re.IGNORECASE),
}
# One stock phrase is normal; two different ones form the cluster.
BOILERPLATE_MINIMUM = 2

# Terms with separate legal meanings. Both in one text can be deliberate.
TERM_PAIRS = (
    ("Einwilligung", r"\bEinwilligung\w*\b", "Zustimmung", r"\bZustimmung\w*\b"),
)


def finding(kind: str, message: str, evidence: list[str], spans: list[tuple[int, int]]) -> dict:
    return {
        "pattern": 0,
        "kind": kind,
        "severity": "warning",
        "advisory": True,
        "message": message,
        "evidence": evidence,
        "spans": text_scope.serialize_spans(spans),
    }


def sentence_around(text: str, start: int, end: int) -> str:
    left = 0
    for edge in SENTENCE_EDGE_RE.finditer(text, 0, start):
        left = edge.end()
    right = SENTENCE_EDGE_RE.search(text, end)
    return text[left : right.start() if right else len(text)]


def lint(text: str) -> dict:
    prose = text_scope.mask_text(text, scope=text_scope.AUTHORED_PROSE)
    findings: list[dict] = []

    outdated = {label: [m.span() for m in regex.finditer(prose)] for label, regex in OUTDATED_REFERENCES.items()}
    outdated = {label: spans for label, spans in outdated.items() if spans}
    if outdated:
        findings.append(
            finding(
                "outdated_reference",
                "Überholte Bezeichnung oder Norm; Rechtsstand prüfen, historische Nennung stehen lassen",
                list(outdated),
                [span for spans in outdated.values() for span in spans],
            )
        )

    claims = [
        match
        for match in ABSOLUTE_CLAIM_RE.finditer(prose)
        if not NEGATION_RE.search(sentence_around(prose, *match.span()))
    ]
    if claims:
        findings.append(
            finding(
                "absolute_compliance_claim",
                "Absolute Konformitäts- oder Sicherheitszusage; Beleg oder Einschränkung nötig",
                [match.group(0) for match in claims],
                [match.span() for match in claims],
            )
        )

    phrases = {label: [m.span() for m in regex.finditer(prose)] for label, regex in BOILERPLATE.items()}
    phrases = {label: spans for label, spans in phrases.items() if spans}
    if len(phrases) >= BOILERPLATE_MINIMUM:
        findings.append(
            finding(
                "privacy_boilerplate_cluster",
                "Häufung austauschbarer Datenschutz-Floskeln",
                list(phrases),
                [span for spans in phrases.values() for span in spans],
            )
        )

    for left_label, left, right_label, right in TERM_PAIRS:
        left_spans = [m.span() for m in re.finditer(left, prose, re.IGNORECASE)]
        right_spans = [m.span() for m in re.finditer(right, prose, re.IGNORECASE)]
        if left_spans and right_spans:
            findings.append(
                finding(
                    "legal_term_pair",
                    "Begriffe mit verschiedener rechtlicher Bedeutung; prüfen, ob beide gewollt sind",
                    [left_label, right_label],
                    left_spans + right_spans,
                )
            )
    return {"ok": not findings, "findings": findings}


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lint privacy-specific wording (advisory, no legal assessment).")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="Static smoke-test text; use --file for user text.")
    source.add_argument("--file", type=Path, help="UTF-8 text file to lint.")
    args = parser.parse_args(argv)
    require_file(parser, args.file, "--file")
    return args


@handle_cli_input_errors
def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    report = lint(args.text if args.text is not None else read_user_text(args.file))
    print_json(report)
    return resolve_exit_code("never", report["findings"])


if __name__ == "__main__":
    raise SystemExit(main())

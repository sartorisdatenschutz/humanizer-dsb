#!/usr/bin/env python3
"""Conservatively compare before/after passages for factual anchor drift."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import rhythm_lint
from syntax_lint import precise_context
from cli_output import (
    CliInputError,
    atomic_write_text,
    handle_cli_input_errors,
    print_json,
    read_json_object,
    read_user_text,
    require_file,
    resolve_exit_code,
)


# 3: norm anchors cover Art./ErwG, full subdivisions, statute names and case numbers.
LEDGER_SCHEMA_VERSION = 3
LEGACY_LEDGER_SCHEMA_VERSIONS = {1}

# Subdivisions of a norm citation. Only lit./Buchst. take letters, so "Absatz in" stays prose.
NORM_UNIT_PATTERN = (
    r"(?:,?\s*(?:"
    r"(?:Abs\.|Absatz(?:es)?|UAbs\.|Unterabs\.|Unterabsatz|S\.|Satz|Nr\.|Nrn\.|Nummer|Alt\.|Alternative"
    r"|Hs\.|Halbs\.|Halbsatz|Ziff\.|Ziffer)\s*\d+[a-z]?\b"
    r"|(?:lit\.|Buchst\.|Buchstaben?)\s*[a-z]{1,2}\b(?:\s*(?:,|und|oder|bis|[-–])\s*[a-z]\b(?!\.))*"
    r"|ff?\.(?!\w)"
    r"))*"
)
NORM_STATUTE_PATTERN = (
    r"(?:\s*(?:der\s+|des\s+)?(?:DS-?GVO|GDPR|BDSG|LDSG|BayDSG|HDSIG|DSG\s+NRW|KDG|DSG-EKD|TDDDG|TTDSG|TMG|DDG|TKG"
    r"|KI-VO|KI-Verordnung|AI\s+Act|NIS-?2(?:-Richtlinie)?|BSIG|DORA|HinSchG|GeschGehG|BetrVG|AGG|AO|HGB|BGB|StGB"
    r"|StPO|UWG|UrhG|KUG|GRCh|GG|AEUV|EUV|SGB\s+[IVX]+)(?!\w))?"
)
NORM_RE = re.compile(
    r"(?:§+\s*\d+[a-zA-Z]*"
    r"|\b(?:Art\.|Artikel[sn]?)\s*\d+[a-z]?\b"
    r"|\b(?:ErwG\.?|EG|Erwägungsgr(?:und|undes|ünde))\s*\d+\b)"
    + NORM_UNIT_PATTERN
    + NORM_STATUTE_PATTERN
    + r"|\bECLI:[A-Z]{2}:[A-Z0-9]+:\d{4}:[A-Z0-9.]+\b"
    r"|\b[CT][-‑]\d+/\d{2}(?:\s+P\b)?"
    r"|\b(?:[IVX]+|\d+)\s+[A-Z][A-Za-z]{0,4}(?:\s*\([A-Za-z]+\))?\s+\d+/\d{2}\b"
)
# Long and short spellings of one citation are the same anchor, not a drift.
NORM_KEY_REPLACEMENTS = (
    (re.compile(r"\bArtikel[sn]?"), "Art."),
    (re.compile(r"\b(?:ErwG\.?|EG|Erwägungsgr(?:undes|und|ünde))(?=\s*\d)"), "ErwG"),
    (re.compile(r"\b(?:Unterabsatz|Unterabs\.)"), "UAbs."),
    (re.compile(r"\bAbsatz(?:es)?"), "Abs."),
    (re.compile(r"\b(?:Halbsatz|Halbs\.)"), "Hs."),
    (re.compile(r"\bSatz"), "S."),
    (re.compile(r"\b(?:Nummer|Nrn\.)"), "Nr."),
    (re.compile(r"\bZiffer"), "Ziff."),
    (re.compile(r"\bAlternative"), "Alt."),
    (re.compile(r"\b(?:Buchstaben?|Buchst\.)"), "lit."),
    (re.compile(r"\bDS-GVO"), "DSGVO"),
    (re.compile(r"\b(?:der|des)\s+"), ""),
    (re.compile(r"[\s,]+"), ""),
)

ANCHOR_PATTERNS = {
    "number": re.compile(
        r"(?<![\w.,])"
        r"(?:(?:mindestens|höchstens|hoechstens|mehr\s+als|weniger\s+als|über|ueber|unter|bis\s+zu)\s+|[+\-−]\s*|[vV])?"
        r"\d+(?:[.,]\d+)*"
        r"(?:\s*(?:%|Prozent|€|Euro|EUR|km|kg|Mio\.?|Millionen))?"
        r"(?!\w)",
        re.IGNORECASE,
    ),
    "date": re.compile(
        r"\b(?:\d{1,2}\.\s*(?:Januar|Februar|März|Maerz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s+\d{4}|\d{4}-\d{2}-\d{2})\b",
        re.IGNORECASE,
    ),
    "url": re.compile(r"https?://[^\s<>)]+"),
    "doi": re.compile(r"\b(?:doi:\s*)?10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b", re.IGNORECASE),
    "paragraph": NORM_RE,
    "code": re.compile(r"`[^`\r\n]+`"),
}

VALID_QUOTE_PATTERNS = (
    re.compile(r'„([^„“"]{3,})[“"]'),
    re.compile(r"‚([^‚‘]{3,})‘"),
    re.compile(r"“([^“”]{3,})”"),
    re.compile(r"«([^«»]{3,})»"),
    re.compile(r"»([^«»]{3,})«"),
    re.compile(r"‹([^‹›]{3,})›"),
    re.compile(r"›([^‹›]{3,})‹"),
    re.compile(r'"([^"]{3,})"'),
    re.compile(r"(?<!\w)'([^']{3,})'(?!\w)"),
)

QUOTE_PATTERNS = VALID_QUOTE_PATTERNS + (
    # Preserve quoted content even when Unicode lint still needs to repair a
    # mismatched closer. Valid pairs above remain the preferred extraction.
    re.compile(r'["„“”«»‹›]([^"„“”«»‹›]{3,})["„“”«»‹›]'),
    re.compile(r"(?<!\w)[‚‘’']([^‚‘’']{3,})[‚‘’'](?!\w)"),
)

# Schema-v1 ledgers contain anchors produced by these exact patterns. Keep
# their after-side extraction stable even as the current extractor improves.
LEGACY_ANCHOR_PATTERNS = {
    "number": re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|Prozent|Euro|EUR|km|kg|Mio\.?|Millionen)?\b", re.IGNORECASE),
    "date": re.compile(
        r"\b(?:\d{1,2}\.\s*(?:Januar|Februar|März|Maerz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s+\d{4}|\d{4}-\d{2}-\d{2})\b",
        re.IGNORECASE,
    ),
    "url": re.compile(r"https?://[^\s<>)]+"),
    "doi": re.compile(r"\b(?:doi:\s*)?10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b", re.IGNORECASE),
    "paragraph": re.compile(r"§+\s*\d+[a-zA-Z]*(?:\s*Abs\.\s*\d+)?"),
    "code": re.compile(r"`[^`\r\n]+`"),
    "quote": re.compile(r'["„“‚‘”\']([^"„“‚‘”\']{3,})["„“‚‘”\']'),
}

AUTHORITY_MARKERS = {
    "strong": {
        "belegt",
        "beweist",
        "zeigt",
        "nachweislich",
        "muss",
        "immer",
        "zweifellos",
        "zweifelsfrei",
        "spricht klar dafür",
        "spricht klar dafuer",
        "spricht eindeutig dafür",
        "spricht eindeutig dafuer",
    },
    "weak": {
        "kann",
        "koennte",
        "könnte",
        "vermutlich",
        "moeglicherweise",
        "möglicherweise",
        "laut",
        "scheint",
        "nicht sicher",
        "unsicher",
        "unklar",
        "fraglich",
        "womöglich",
        "womoeglich",
        "eventuell",
        "dürfte",
        "duerfte",
        "unter umständen",
        "unter umstaenden",
        "ich vermute",
        "ich glaube",
    },
}
# Normative wording that stylistic smoothing tends to soften ("muss" -> "sollte",
# "unverzüglich" -> "zeitnah"). Counted per class, because a text can contain several duties.
OBLIGATION_PATTERNS = {
    "muss/müssen": re.compile(r"\b(?:muss|muß|müssen|muessen|müsse|müsste[n]?)\b", re.IGNORECASE),
    "verpflichtet": re.compile(r"\b(?:verpflichte\w*|verpflichtung\w*|pflicht)\b", re.IGNORECASE),
    "unzulässig/verboten": re.compile(r"\b(?:unzulässig\w*|unzulaessig\w*|verboten\w*|untersagt\w*)\b", re.IGNORECASE),
    "unverzüglich": re.compile(r"\b(?:unverzüglich\w*|unverzueglich\w*)\b", re.IGNORECASE),
    "erforderlich": re.compile(r"\berforderlich\w*\b", re.IGNORECASE),
}
PERMISSION_RE = re.compile(r"\b(?:darf|dürfen|duerfen|dürfe)\b", re.IGNORECASE)
PROHIBITION_RE = re.compile(r"\b(?:nicht|nur|kein\w*|nie|niemals|weder)\b", re.IGNORECASE)
# "nicht nur" and "nicht zuletzt" are rhetoric, not negations.
NEGATION_RE = re.compile(
    r"\b(?:nicht(?!\s+(?:nur|allein|bloß|bloss|zuletzt)\b)|kein\w*|nie|niemals|weder|ohne)\b", re.IGNORECASE
)
PERMISSIVE_RE = re.compile(r"\b(?:kann|können|koennen|könne|könnte[n]?)\b", re.IGNORECASE)
_NUMBER_WORD = r"(?:ein(?:e[nmrs]?)?|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf|vierzehn|zwanzig|dreißig)"
# Digits are number anchors already; statutory periods are usually spelled out.
SPELLED_PERIOD_RE = re.compile(
    rf"\b({_NUMBER_WORD})\s+(?:(?:weitere[nrs]?|volle[nrs]?)\s+)?(Stunde|Tag|Werktag|Arbeitstag|Woche|Monat|Quartal|Jahr)(?:e[sn]?|n|s)?\b",
    re.IGNORECASE,
)
QUALIFIERS = {
    label: re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE)
    for label, pattern in {
        "in der Regel": r"in\s+der\s+Regel|regelmäßig|im\s+Regelfall",
        "grundsätzlich": r"grundsätzlich|im\s+Grundsatz",
        "voraussichtlich": r"voraussichtlich",
        "meist/häufig": r"meist(?:ens)?|häufig|oft|überwiegend|vielfach",
        "jederzeit": r"jederzeit",
        "frühestens/spätestens": r"frühestens|spätestens",
        "vorherig": r"vorherige[nrsm]?|vorab|im\s+Voraus",
        "schriftlich/Textform": r"schriftlich\w*|Schriftform|(?:in\s+)?Textform|elektronisch\w*",
        "möglichst": r"möglichst|nach\s+Möglichkeit",
        "insbesondere": r"insbesondere",
        "es sei denn": r"es\s+sei\s+denn|außer(?:\s+wenn)?|ausgenommen|mit\s+Ausnahme",
        "soweit/sofern": r"soweit|sofern|insoweit",
        "vorbehaltlich": r"vorbehaltlich|unter\s+(?:dem\s+)?Vorbehalt",
        "gegebenenfalls": r"gegebenenfalls|ggf|unter\s+Umständen",
        "nur/ausschließlich": r"(?<!nicht\s)nur|ausschließlich|lediglich",
        "mindestens/höchstens": r"mindestens|höchstens|bis\s+zu",
        "Bewertungsvorbehalt": r"nach\s+(?:derzeitigem|aktuellem)\s+Stand|nach\s+(?:unserer|meiner)\s+(?:Auffassung|Einschätzung)|unseres\s+Erachtens",
        "immer/stets": r"immer|stets|ausnahmslos|in\s+jedem\s+Fall",
    }.items()
}
# Within one group the terms are legally distinct; one losing ground to another is a swap.
LEGAL_TERM_GROUPS = tuple(
    {label: re.compile(rf"\b(?:{pattern})", re.IGNORECASE) for label, pattern in group.items()}
    for group in (
        {
            "Verantwortlicher": r"(?<!gemeinsam\s)Verantwortliche[nrs]?\b",
            "gemeinsam Verantwortliche": r"gemeinsam\s+Verantwortliche\w*",
            "Auftragsverarbeiter": r"(?:Unter)?Auftragsverarbeiter\w*",
            "Datenschutzbeauftragter": r"Datenschutzbeauftragte\w*",
            "betroffene Person": r"betroffene[nr]?\s+Person\w*|Betroffene[nrs]?\b",
            "Aufsichtsbehörde": r"Aufsichtsbehörde\w*",
            "Gericht": r"Gericht(?:e|en|s|es)?\b",
            "Betriebsrat": r"Betriebsrat\w*",
        },
        {
            "Einwilligung": r"Einwilligung\w*",
            "Zustimmung": r"Zustimmung\w*",
            "Genehmigung": r"Genehmigung\w*",
            "berechtigtes Interesse": r"berechtigte[ns]?\s+Interesse\w*",
        },
        {"Widerruf": r"Widerruf\w*|widerruf\w*", "Widerspruch": r"Widerspruch\w*|widersprech\w*"},
        {"anonymisiert": r"anonym\w*", "pseudonymisiert": r"pseudonym\w*"},
        {
            "Löschung": r"(?:ge)?lösch\w*",
            "Einschränkung der Verarbeitung": r"Einschränkung\s+der\s+Verarbeitung",
            "Sperrung": r"(?:ge)?sperr(?:ung|en|t)\w*",
            "Berichtigung": r"berichtig\w*",
        },
        {
            "personenbezogene Daten": r"personenbezogene[nr]?\s+Daten",
            "sensible Daten": r"sensible[nr]?\s+Daten",
        },
        {
            "Datenschutz": r"Datenschutz(?:es)?\b",
            "Datensicherheit": r"Datensicherheit",
            "Informationssicherheit": r"Informationssicherheit",
            "IT-Sicherheit": r"IT-Sicherheit\b",
        },
    )
)
DIRECTION_MARKERS = {
    "increase": {
        "erhoeht",
        "erhoehte",
        "erhöht",
        "erhöhte",
        "gestiegen",
        "stieg",
        "stiegen",
        "steigt",
        "verbessert",
        "verbesserte",
        "zunahm",
    },
    "decrease": {
        "gesunken",
        "nahm ab",
        "reduziert",
        "reduzierte",
        "sank",
        "sanken",
        "senkt",
        "senkte",
        "verringert",
        "verringerte",
    },
    "support": {
        "belegt", "belegte", "belegten", "belegter", "belegtes", "belegtem",
        "bestätigt", "bestaetigt", "stützt", "stuetzt",
    },
    "refute": {
        "widerlegt", "widerlegte", "widerlegten", "widerlegter", "widerlegtes", "widerlegtem",
        "entkräftet", "entkraeftet", "widerspricht",
    },
}

# German proper names only need the Latin blocks through Latin Extended-B.
UNICODE_UPPERCASE = "".join(
    chr(codepoint)
    for codepoint in range(0x250)
    if chr(codepoint).isalpha() and chr(codepoint).isupper()
)
CAPITALIZED_RE = re.compile(
    rf"\b(?:[{UNICODE_UPPERCASE}][\wÄÖÜäöüß-]+(?:\s+[{UNICODE_UPPERCASE}][\wÄÖÜäöüß-]+){{0,3}})\b"
)
DETERMINERS = {
    "der", "die", "das", "des", "dem", "den",
    "ein", "eine", "einer", "eines", "einem", "einen",
    "im", "am", "zum", "zur", "beim", "vom", "ins", "ans", "aufs",
}
ABSTRACT_NOUN_STOPLIST = {
    "lösung", "loesung", "problem", "priorität", "prioritaet", "herausforderung",
    "bedeutung", "aspekt", "aspekte", "faktor", "faktoren", "prozess", "prozesse",
    "maßnahme", "massnahme", "ziel", "ziele", "ansatz", "ergebnis", "ergebnisse",
    "vorteil", "vorteile", "nachteil", "nachteile", "grundlage", "rahmen",
    "bereich", "bereiche", "thema", "themen", "inhalt", "inhalte", "beispiel",
    "beispiele", "möglichkeit", "moeglichkeit", "entwicklung", "zukunft",
}
COMMON_SENTENCE_STARTS = {
    "Der",
    "Die",
    "Das",
    "Ein",
    "Eine",
    "Im",
    "In",
    "Nach",
    "Vor",
    "Zu",
    "Für",
    "Mit",
    "Ohne",
    "Sie",
    "Ihnen",
    "Ihr",
    "Ihre",
}


def precise_status(precise: bool) -> dict | None:
    status, _ = precise_context(precise)
    return status


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).strip(".,;:()[]")


def name_key(value: str) -> str:
    return value.casefold()


def number_key(value: str) -> str:
    normalized = normalize(value).casefold()
    normalized = re.sub(r"\s*(?:%|prozent)$", " %", normalized)
    return re.sub(r"\s*(?:€|euro|eur)$", " euro", normalized)


def norm_key(value: str) -> str:
    normalized = normalize(value)
    for pattern, replacement in NORM_KEY_REPLACEMENTS:
        normalized = pattern.sub(replacement, normalized)
    return normalized


def sentences(text: str) -> list[str]:
    """Split abbreviation-safe; a full stop in "Art. 28 Abs. 2" must not end a sentence."""
    return [
        sentence
        for block in re.split(r"(?:\r?\n[ \t]*){2,}", text)
        for sentence in rhythm_lint.split_sentences(re.sub(r"\s+", " ", block))
    ]


def weakened_obligations(before: str, after: str) -> list[str]:
    labels = [
        label
        for label, pattern in OBLIGATION_PATTERNS.items()
        if len(pattern.findall(after)) < len(pattern.findall(before))
    ]

    def prohibitions(text: str) -> int:
        return sum(
            bool(PERMISSION_RE.search(sentence) and PROHIBITION_RE.search(sentence)) for sentence in sentences(text)
        )

    if prohibitions(after) < prohibitions(before):
        labels.append("nicht dürfen")
    return labels


def qualifier_changes(before: str, after: str) -> tuple[list[str], list[str]]:
    removed, added = [], []
    for label, pattern in QUALIFIERS.items():
        difference = len(pattern.findall(after)) - len(pattern.findall(before))
        if difference < 0:
            removed.append(label)
        elif difference > 0:
            added.append(label)
    return removed, added


LEGAL_TEXT_RE = re.compile(
    r"\b(?:muss|müssen|darf|dürfen|soll(?:te)?[n]?|kann|können|[Vv]erpflicht\w*|[Pp]flicht\w*|erforderlich\w*|(?:un)?zulässig\w*"
    r"|verboten|untersagt|unverzüglich|Frist\w*|Recht(?:e|s)?|\w+recht|Urteil\w*|Beschluss\w*|DSK|EDSA|EuGH|EuG|BGH|BAG|BVerwG"
    r"|Aufsichtsbehörde\w*|Verantwortliche\w*|Auftragsverarbeiter\w*|Datenschutzbeauftragte\w*|Betroffene\w*"
    r"|Einwilligung\w*|personenbezogen\w*|gelöscht|Löschung\w*)\b"
)
# Words that a rewrite may shuffle freely without touching the statement.
FUNCTION_WORDS = frozenset(
    """der die das den dem des ein eine einen einem einer eines und aber auch sowie dass daß ob als wie so zu zum zur
    in im an am auf aus bei beim mit von vom nach für über unter durch um gemäß laut es er sie ihr ihre ihren ihrem
    sein seine seinen seiner ihm ihn ihnen sich wir uns unser unsere dies diese dieser dieses diesen diesem dabei dazu
    damit daher deshalb darüber hinaus zudem außerdem ferner zunächst hier dort ist sind war wird werden wurde worden sei
    hat haben hatte weil da denn doch noch schon nun""".split()
)


def sentence_changes(before: str, after: str) -> list[str]:
    """List word-level differences per sentence as a reading aid for legal texts.

    Word lists cannot cover every way to shift a legal statement, so this reports what
    changed and leaves the judgement to the reader. Pure reordering stays silent, except
    when the order of two roles changed ("A informiert B" / "B informiert A").
    """
    if before == after or not (NORM_RE.search(before) or LEGAL_TEXT_RE.search(before)):
        return []

    def words(sentence: str) -> dict[str, str]:
        tokens = rhythm_lint.tokens(NORM_RE.sub(" ", sentence))
        return {t.casefold(): t for t in tokens if t.casefold() not in FUNCTION_WORDS}

    def roles(sentence: str) -> list[str]:
        found = [(m.start(), label) for label, p in LEGAL_TERM_GROUPS[0].items() for m in p.finditer(sentence)]
        return [label for _, label in sorted(found)]

    after_sentences = sentences(after)
    unchanged = set(after_sentences)
    candidates = [(words(sentence), sentence) for sentence in after_sentences]
    changes = []
    for sentence in sentences(before):
        if sentence in unchanged:
            continue
        old = words(sentence)
        scores = [len(old.keys() & new.keys()) / max(1, len(old.keys() | new.keys())) for new, _ in candidates]
        best = max(range(len(scores)), key=scores.__getitem__, default=None)
        label = sentence if len(sentence) <= 60 else sentence[:57].rstrip() + "..."
        if best is None or scores[best] < 0.2:
            changes.append(f"{label}: kein entsprechender Satz mehr")
            continue
        # A split sentence continues in its neighbours; words kept there are not lost.
        nearby = {word for new, _ in candidates[max(0, best - 1) : best + 2] for word in new}
        lost = [surface for key, surface in old.items() if key not in nearby]
        gained = [surface for key, surface in candidates[best][0].items() if key not in old]
        order = roles(sentence), roles(candidates[best][1])
        notes = [f"-{word}" for word in lost] + [f"+{word}" for word in gained]
        if len(set(order[0])) > 1 and sorted(order[0]) == sorted(order[1]) and order[0] != order[1]:
            notes.append("Reihenfolge der Rollen geändert")
        if notes:
            changes.append(f"{label}: {', '.join(notes)}")
    return changes


def changed_periods(before: str, after: str) -> list[str]:
    def periods(text: str) -> Counter:
        return Counter(
            f"{'ein' if m.group(1).casefold().startswith('ein') else m.group(1).casefold()} {m.group(2).capitalize()}"
            for m in SPELLED_PERIOD_RE.finditer(text)
        )

    old, new = periods(before), periods(after)
    return [f"-{item}" for item in (old - new)] + [f"+{item}" for item in (new - old)]


def swapped_legal_terms(before: str, after: str) -> list[str]:
    swaps = []
    for group in LEGAL_TERM_GROUPS:
        delta = {label: len(p.findall(after)) - len(p.findall(before)) for label, p in group.items()}
        lost = [label for label, value in delta.items() if value < 0]
        gained = [label for label, value in delta.items() if value > 0]
        if lost and gained:
            swaps.append(f"{'/'.join(lost)} -> {'/'.join(gained)}")
    return swaps


def moved_norms(before: str, after: str) -> list[str]:
    """Find citations that now sit in a sentence whose content belonged to another citation.

    Sentences are compared by content words. Only a clearly better match that cites a
    different norm counts, so splitting, merging, and reordering sentences stay silent.
    """

    if before == after:
        return []

    def profile(text: str) -> list[tuple[dict[str, str], set[str]]]:
        result = {}
        for sentence in sentences(text):
            norms = {norm_key(m.group(0)): normalize(m.group(0)) for m in NORM_RE.finditer(sentence)}
            words = {w.casefold()[:8] for w in rhythm_lint.tokens(NORM_RE.sub(" ", sentence)) if len(w) > 3}
            if norms and words:
                result[(frozenset(norms), frozenset(words))] = (norms, words)
        return list(result.values())

    def overlap(left: set[str], right: set[str]) -> float:
        return len(left & right) / len(left | right) if left | right else 0.0

    after_profile = profile(after)
    moved = []
    for norms, words in profile(before):
        for key, surface in norms.items():
            here = max((overlap(words, w) for n, w in after_profile if key in n), default=None)
            if here is None:
                continue
            if here >= 0.99:
                continue
            elsewhere = max((overlap(words, w) for n, w in after_profile if not set(n) & set(norms)), default=0.0)
            if elsewhere >= 0.4 and elsewhere > here:
                moved.append(surface)
    return moved


def token_in_named_entity(doc: object, start: int, end: int) -> bool:
    for ent in doc.ents:
        if ent.label_ in {"PER", "ORG", "LOC", "MISC"} and ent.start_char <= start and end <= ent.end_char:
            return True
    return False


def proper_name_anchors(text: str, nlp: object | None = None) -> set[str]:
    # Known default-path gap: single-token common nouns after verbs that are
    # not in the stoplist (e.g. "hat Relevanz") still slip through as
    # proper_name; --precise can filter that class with spaCy NER.
    names: set[str] = set()
    doc = nlp(text) if nlp is not None else None
    for match in CAPITALIZED_RE.finditer(text):
        raw = match.group(0)
        tokens = raw.split()
        pos = 0
        while tokens and (tokens[0] in COMMON_SENTENCE_STARTS or tokens[0].lower() in DETERMINERS):
            pos = raw.index(tokens[0], pos) + len(tokens[0])
            tokens = tokens[1:]
        if not tokens:
            continue
        value = normalize(" ".join(tokens))
        if len(value) <= 2:
            continue
        if value.lower() in {"prozent", "euro", "eur"}:
            continue
        if len(tokens) >= 2:
            names.add(value)
            continue
        token = tokens[0]
        if re.search(r"\d", token) or token[1:] != token[1:].lower():
            names.add(value)
            continue
        token_start = match.start() + raw.index(token, pos)
        token_end = token_start + len(token)
        # The checks below only look at what directly precedes the token; the full prefix was quadratic.
        prefix = text[max(0, token_start - 200) : token_start]
        preceding = re.search(r"([\wÄÖÜäöüß-]+)\s+$", prefix)
        if preceding and preceding.group(1).lower() in DETERMINERS:
            continue
        if not prefix.strip() or re.search(r"[.!?:]\s+$", prefix) or re.search(r"\n[ \t]*$", prefix):
            continue
        if token.lower() in ABSTRACT_NOUN_STOPLIST:
            continue
        if doc is not None and not token_in_named_entity(doc, token_start, token_end):
            continue
        names.add(value)
    return names


def anchors(text: str, nlp: object | None = None) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {kind: set() for kind in anchor_kinds()}
    for kind, pattern in ANCHOR_PATTERNS.items():
        for match in pattern.finditer(text):
            normalized = normalize(match.group(0))
            if normalized:
                result[kind].add(normalized)

    for pattern in QUOTE_PATTERNS:
        for match in pattern.finditer(text):
            normalized = normalize(match.group(1))
            if normalized:
                result["quote"].add(normalized)

    result["proper_name"] = proper_name_anchors(text, nlp=nlp)
    return result


def legacy_anchors(text: str, nlp: object | None = None) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {kind: set() for kind in anchor_kinds()}
    for kind, pattern in LEGACY_ANCHOR_PATTERNS.items():
        for match in pattern.finditer(text):
            value = match.group(1) if kind == "quote" else match.group(0)
            normalized = normalize(value)
            if normalized:
                result[kind].add(normalized)
    result["proper_name"] = proper_name_anchors(text, nlp=nlp)
    return result


def authority_profile(text: str) -> dict[str, set[str]]:
    lowered = text.lower()
    return {
        level: {marker for marker in markers if re.search(rf"\b{re.escape(marker)}\b", lowered)}
        for level, markers in AUTHORITY_MARKERS.items()
    }


def authority_level(profile: dict[str, set[str]]) -> int:
    """Return the assertion level; hedges are evaluated separately."""
    return 1 if profile["strong"] else 0


def direction_profile(text: str) -> set[str]:
    lowered = text.lower()
    result: set[str] = set()
    for direction, markers in DIRECTION_MARKERS.items():
        if any(re.search(rf"\b{re.escape(marker)}\b", lowered) for marker in markers):
            result.add(direction)
    return result


def add_finding(findings: list[dict], severity: str, kind: str, message: str, values: list[str]) -> None:
    findings.append({"severity": severity, "kind": kind, "message": message, "values": sorted(values)})


def anchor_kinds() -> tuple[str, ...]:
    return tuple(ANCHOR_PATTERNS) + ("quote", "proper_name")


def serializable_anchors(anchor_map: dict[str, set[str]]) -> dict[str, list[str]]:
    return {kind: sorted(anchor_map.get(kind, set())) for kind in anchor_kinds()}


def anchor_counts(anchor_map: dict[str, set[str]]) -> dict[str, int]:
    return {kind: len(anchor_map.get(kind, set())) for kind in anchor_kinds()}


def add_anchor_findings(
    findings: list[dict],
    before_anchors: dict[str, set[str]],
    after_anchors: dict[str, set[str]],
) -> None:
    hard_kinds = {"number", "date", "url", "doi", "paragraph", "code", "quote"}
    for kind in sorted(anchor_kinds()):
        if kind == "proper_name":
            # Compare capitalization-insensitively, but report the original
            # surface forms. Suffix stripping would hide real name changes.
            before_keys = {name_key(value) for value in before_anchors.get(kind, set())}
            after_keys = {name_key(value) for value in after_anchors.get(kind, set())}
            removed = {value for value in before_anchors.get(kind, set()) if name_key(value) not in after_keys}
            added = {value for value in after_anchors.get(kind, set()) if name_key(value) not in before_keys}
        elif kind in {"number", "paragraph"}:
            key = number_key if kind == "number" else norm_key
            before_keys = {key(value) for value in before_anchors.get(kind, set())}
            after_keys = {key(value) for value in after_anchors.get(kind, set())}
            removed = {value for value in before_anchors.get(kind, set()) if key(value) not in after_keys}
            added = {value for value in after_anchors.get(kind, set()) if key(value) not in before_keys}
        else:
            removed = before_anchors.get(kind, set()) - after_anchors.get(kind, set())
            added = after_anchors.get(kind, set()) - before_anchors.get(kind, set())
        severity = "blocker" if kind in hard_kinds else "warning"
        if removed:
            add_finding(findings, severity, f"removed_{kind}", f"{kind} anchor removed or changed.", list(removed))
        if added:
            add_finding(findings, severity, f"added_{kind}", f"New {kind} anchor introduced.", list(added))


def lint_with_anchors(
    before_anchors: dict[str, set[str]],
    after: str,
    precise: bool = False,
    legacy: bool = False,
) -> list[dict]:
    _, nlp = precise_context(precise)
    findings: list[dict] = []
    after_anchors = legacy_anchors(after, nlp=nlp) if legacy else anchors(after, nlp=nlp)
    add_anchor_findings(findings, before_anchors, after_anchors)
    return findings


def lint(before: str, after: str, precise: bool = False) -> list[dict]:
    _, nlp = precise_context(precise)
    findings: list[dict] = []
    add_anchor_findings(findings, anchors(before, nlp=nlp), anchors(after, nlp=nlp))

    before_auth = authority_profile(before)
    after_auth = authority_profile(after)
    stronger = after_auth["strong"] if authority_level(after_auth) > authority_level(before_auth) else set()
    weaker_removed = before_auth["weak"] - after_auth["weak"]
    if stronger:
        add_finding(findings, "blocker", "authority_strengthened", "Authority marker was strengthened.", list(stronger))
    if weaker_removed and after_auth["strong"]:
        add_finding(findings, "warning", "hedge_removed", "Hedging may have been removed.", list(weaker_removed))

    weakened = weakened_obligations(before, after)
    if weakened:
        add_finding(
            findings,
            "warning",
            "obligation_weakened",
            "Normative wording occurs less often than before; check that no duty was softened.",
            weakened,
        )

    before_negations, after_negations = (len(NEGATION_RE.findall(text)) for text in (before, after))
    if before_negations != after_negations:
        add_finding(
            findings,
            "warning",
            "negation_changed",
            "Number of negations changed; check that no prohibition or exception flipped.",
            [f"{before_negations} -> {after_negations}"],
        )
    before_options, after_options = (len(PERMISSIVE_RE.findall(text)) for text in (before, after))
    if before_options != after_options:
        add_finding(
            findings,
            "warning",
            "permission_changed",
            "Number of optional statements (kann/können) changed; check the legal consequence.",
            [f"{before_options} -> {after_options}"],
        )
    periods = changed_periods(before, after)
    if periods:
        add_finding(findings, "warning", "period_changed", "Spelled-out period changed.", periods)
    removed_qualifiers, added_qualifiers = qualifier_changes(before, after)
    if removed_qualifiers:
        add_finding(
            findings, "warning", "qualifier_removed", "Restriction or exception was removed.", removed_qualifiers
        )
    if added_qualifiers:
        add_finding(findings, "warning", "qualifier_added", "Restriction or exception was added.", added_qualifiers)
    swaps = swapped_legal_terms(before, after)
    if swaps:
        add_finding(findings, "warning", "legal_term_changed", "Legally distinct terms were exchanged.", swaps)
    moved = moved_norms(before, after)
    if moved:
        add_finding(
            findings, "warning", "norm_moved", "Citation now supports a different statement than before.", moved
        )

    changed_sentences = sentence_changes(before, after)
    if changed_sentences:
        add_finding(
            findings,
            "info",
            "sentence_changed",
            "Sentences with changed wording; read each one against the original.",
            changed_sentences,
        )

    before_direction = direction_profile(before)
    after_direction = direction_profile(after)
    opposite_directions = (("increase", "decrease"), ("support", "refute"))
    if any(
        (left in before_direction and right not in before_direction and right in after_direction)
        or (right in before_direction and left not in before_direction and left in after_direction)
        for left, right in opposite_directions
    ):
        add_finding(
            findings,
            "blocker",
            "claim_direction_changed",
            "Claim direction changed between increase and decrease.",
            sorted(before_direction | after_direction),
        )

    return findings


def load_text(value: str | None, path: Path | None) -> str:
    if path is not None:
        return read_user_text(path)
    return value or ""


def extraction_policy(precise: bool) -> tuple[dict[str, str], object | None]:
    _, nlp = precise_context(precise)
    if nlp is None:
        return {"mode": "default"}, None

    meta = getattr(nlp, "meta", {})
    return {
        "mode": "spacy_ner",
        "model": str(meta.get("name") or "unknown"),
        "model_version": str(meta.get("version") or "unknown"),
    }, nlp


def write_ledger(text: str, path: Path, precise: bool = False) -> dict[str, set[str]]:
    policy, nlp = extraction_policy(precise)
    before_anchors = anchors(text, nlp=nlp)
    data = {
        "schema_version": LEDGER_SCHEMA_VERSION,
        "extraction_policy": policy,
        "anchors": serializable_anchors(before_anchors),
    }
    try:
        atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    except OSError as error:
        reason = error.strerror or str(error)
        raise CliInputError(f"{path}: cannot write ledger: {reason}") from error
    return before_anchors


def load_ledger_document(path: Path) -> tuple[dict[str, set[str]], dict[str, str] | None]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"{path}: cannot read ledger: {exc.strerror}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc.msg}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"{path}: ledger must be a JSON object")
    schema_version = data.get("schema_version")
    if schema_version not in LEGACY_LEDGER_SCHEMA_VERSIONS | {LEDGER_SCHEMA_VERSION}:
        raise ValueError(f"{path}: unsupported schema_version {data.get('schema_version')!r}")
    policy = data.get("extraction_policy")
    if schema_version == LEDGER_SCHEMA_VERSION:
        if not isinstance(policy, dict) or policy.get("mode") not in {"default", "spacy_ner"}:
            raise ValueError(f"{path}: missing or invalid 'extraction_policy' object")
        expected_keys = {"mode"} if policy["mode"] == "default" else {"mode", "model", "model_version"}
        if set(policy) != expected_keys or not all(isinstance(value, str) for value in policy.values()):
            raise ValueError(f"{path}: invalid 'extraction_policy' fields")
    else:
        policy = None
    ledger_anchors = data.get("anchors")
    if not isinstance(ledger_anchors, dict):
        raise ValueError(f"{path}: missing or invalid 'anchors' object")

    missing = [kind for kind in anchor_kinds() if kind not in ledger_anchors]
    if missing:
        raise ValueError(f"{path}: ledger anchors missing keys: {', '.join(missing)}")

    result: dict[str, set[str]] = {}
    for kind in anchor_kinds():
        values = ledger_anchors[kind]
        if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
            raise ValueError(f"{path}: ledger anchors.{kind} must be a list of strings")
        result[kind] = set(values)
    return result, policy


def check_fixture(path: Path, precise: bool = False) -> list[dict]:
    data = read_json_object(path, label="fixture", required=("before", "after"))
    findings = lint(data["before"], data["after"], precise=precise)
    expected = data.get("expect_kinds")
    ok = True
    if expected is not None:
        actual = {item["kind"] for item in findings}
        ok = actual == set(expected)
    return [{"fixture": str(path), "ok": ok, "findings": findings}]


def check_fixtures(path: Path, precise: bool = False) -> list[dict]:
    files = sorted(path.glob("*.json")) if path.is_dir() else [path]
    if not files or not all(file_path.is_file() for file_path in files):
        raise ValueError(f"{path}: no JSON fixture files found")
    return [item for file_path in files for item in check_fixture(file_path, precise=precise)]


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare before/after passages for factual anchor drift.")
    parser.add_argument("--before", help="Before passage as inline text.")
    parser.add_argument("--after", help="After passage as inline text.")
    parser.add_argument("--before-file", type=Path, help="Read before passage from file.")
    parser.add_argument("--after-file", type=Path, help="Read after passage from file.")
    parser.add_argument("--write-ledger", type=Path, help="Write original before anchors to a JSON ledger and exit.")
    parser.add_argument("--ledger", type=Path, help="Read original anchors from a JSON ledger instead of --before.")
    parser.add_argument("--fixture", type=Path, help="JSON fixture file or directory.")
    parser.add_argument("--precise", action="store_true", help="spaCy-gestützte Verfeinerung, wenn installiert; sonst wirkungslos")
    parser.add_argument("--fail-on", choices=["never", "blocker", "any"], default="blocker", help="Exit 1 threshold: never, blocker (default), or any finding.")
    args = parser.parse_args(argv)
    require_file(parser, args.before_file, "--before-file")
    require_file(parser, args.after_file, "--after-file")
    if args.before is not None and args.before_file is not None:
        parser.error("--before and --before-file are mutually exclusive")
    if args.after is not None and args.after_file is not None:
        parser.error("--after and --after-file are mutually exclusive")
    if args.ledger and (args.before is not None or args.before_file is not None):
        parser.error("--ledger cannot be combined with --before or --before-file")
    if args.ledger and args.write_ledger:
        parser.error("--ledger cannot be combined with --write-ledger")
    if args.fixture and (args.ledger or args.write_ledger):
        parser.error("--fixture cannot be combined with --ledger or --write-ledger")
    has_before = args.before is not None or args.before_file is not None
    has_after = args.after is not None or args.after_file is not None
    if args.fixture:
        if has_before or has_after:
            parser.error("--fixture cannot be combined with before/after arguments")
    elif args.write_ledger:
        if not has_before:
            parser.error("--write-ledger requires --before or --before-file")
        if has_after:
            parser.error("--write-ledger cannot be combined with --after or --after-file")
    elif args.ledger:
        if not has_after:
            parser.error("--ledger requires --after or --after-file")
    elif not has_before or not has_after:
        parser.error("pair mode requires one before source and one after source")
    return args


@handle_cli_input_errors
def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.fixture:
        try:
            results = check_fixtures(args.fixture, precise=args.precise)
        except (OSError, ValueError, json.JSONDecodeError, KeyError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        report = {"ok": all(item["ok"] for item in results), "results": results}
        status = precise_status(args.precise)
        if status is not None:
            report["precise"] = status
        print_json(report)
        return 0 if all(item["ok"] for item in results) else 1

    if args.write_ledger:
        before = load_text(args.before, args.before_file)
        before_anchors = write_ledger(before, args.write_ledger, precise=args.precise)
        report = {
            "ok": True,
            "ledger": str(args.write_ledger),
            "anchor_counts": anchor_counts(before_anchors),
        }
        if args.precise:
            report["precise_scope"] = "before_anchors"
        status = precise_status(args.precise)
        if status is not None:
            report["precise"] = status
        print_json(report)
        return 0

    after = load_text(args.after, args.after_file)
    if args.ledger:
        try:
            before_anchors, ledger_policy = load_ledger_document(args.ledger)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        current_policy, _ = extraction_policy(args.precise)
        if ledger_policy is not None and ledger_policy != current_policy:
            print(
                "error: ledger extraction policy does not match this diff run "
                f"(ledger={ledger_policy!r}, current={current_policy!r})",
                file=sys.stderr,
            )
            return 2
        findings = lint_with_anchors(
            before_anchors,
            after,
            precise=args.precise,
            legacy=ledger_policy is None,
        )
        report = {
            "ok": not findings,
            "findings": findings,
            "ledger": str(args.ledger),
            "ledger_extraction_policy": ledger_policy or "legacy_unknown",
        }
        if args.precise:
            report["precise_scope"] = "after_anchors"
    else:
        before = load_text(args.before, args.before_file)
        findings = lint(before, after, precise=args.precise)
        report = {"ok": not findings, "findings": findings}
    status = precise_status(args.precise)
    if status is not None:
        report["precise"] = status
    print_json(report)
    return resolve_exit_code(args.fail_on, findings)


if __name__ == "__main__":
    raise SystemExit(main())

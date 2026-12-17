<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
  <img src="assets/banner-light.svg" alt="Humanizer DSB: deutscher Stil-Editor für Datenschutzbeauftragte" width="100%">
</picture>

# humanizer-dsb

**Datenschutz-Texte ohne KI-Floskeln, mit unveränderter Rechtsaussage.**

[Installation](#installation) · [Benutzung](#benutzung) · [Datenschutz](#datenschutz--sicherheit) · [Dokumentation](#dokumentation)

</div>

<a id="warum-nutzen"></a>

Ein Skill für **Claude Code**, **Codex** und **Claude.ai**. Er redigiert vorhandene deutsche Texte von
Datenschutzbeauftragten: Website, Blog, Newsletter, LinkedIn, Angebot, Schulung, Prüfbericht. Er ist
eine angepasste Fassung von [marmbiz/humanizer-de](https://github.com/marmbiz/humanizer-de) 5.28.4.

Was für die Branche dazukommt:

- **Normschutz:** Wird aus `Art. 6 Abs. 1 lit. f DSGVO` beim Umformulieren `lit. a`, blockiert die
  Vorher-/Nachher-Prüfung. Das gilt auch für Sätze, Nummern, Erwägungsgründe, Aktenzeichen und ECLI.
- **Pflichtenschutz:** Warnungen erscheinen, wenn Pflichten, Verbote, Fristen, Einschränkungen wie
  `in der Regel` oder Rechtsbegriffe verloren gehen oder vertauscht werden.
- **Leseliste:** Für jeden geänderten Satz nennt die Prüfung die verlorenen und neuen Wörter, weil keine
  Wortliste alle Verschiebungen einer Rechtsaussage kennt.
- **Branchenhinweise:** Der Sammelcheck meldet überholte Namen wie TTDSG, absolute Zusagen wie
  „100 % DSGVO-konform“ und gehäufte Datenschutz-Floskeln.
- **Zurückhaltung bei Rechtsdokumenten:** Datenschutzerklärung, AVV, TOM, VVT und DSFA werden nur
  geprüft, solange du nichts anderes verlangst.

```diff
- In Zeiten der Digitalisierung wird Datenschutz immer wichtiger. Verantwortliche müssen eine meldepflichtige Verletzung unverzüglich melden (Art. 33 Abs. 1 DSGVO).
+ Verantwortliche müssen eine meldepflichtige Verletzung unverzüglich melden (Art. 33 Abs. 1 DSGVO).
```

## Installation

Die Befehle setzen voraus, dass das Repository unter `sartorisdatenschutz/humanizer-dsb` erreichbar ist.

### Claude Code

In einer laufenden Sitzung:

```bash
/plugin marketplace add https://github.com/sartorisdatenschutz/humanizer-dsb.git
/plugin install humanizer-dsb@humanizer-dsb
/reload-plugins
```

### Codex

```bash
codex plugin marketplace add sartorisdatenschutz/humanizer-dsb
```

Danach in Codex `/plugins` öffnen, **Humanizer DSB** auswählen, installieren und eine neue Sitzung starten.

### Claude im Browser (claude.ai)

Das ZIP im lokalen Klon bauen und unter **Customize → Skills → Add → Upload a skill** hochladen:

```bash
python scripts/build_skill_bundle.py
```

> [!NOTE]
> **Nicht installiert werden:** Python, Click, spaCy, das deutsche spaCy-Modell, Hunspell,
> LanguageTool oder Java.

### Funktioniert es?

```text
Humanisiere diesen Text im Modus Sachlich:

In Zeiten der Digitalisierung wird Datenschutz immer wichtiger. Mit unserer Lösung sind Sie garantiert rechtssicher auf der sicheren Seite.
```

Die Antwort beginnt mit „Weniger Floskel. Mehr Klarheit.“, nennt den Modus und markiert die absolute Zusage.

Weitere Wege und Updates: [Installationshilfe](docs/installation.md).

## Benutzung

<a id="tipps-zur-nutzung"></a>

Nenne Texttyp, Zielgruppe und Ton:

```text
Humanisiere diesen Newsletter für Geschäftsführer im Modus Sachlich. Fundstellen und Pflichten unverändert lassen.
```

| Modus | Passt zu |
|---|---|
| Locker | LinkedIn, Newsletter |
| Sachlich | Website, Blog, E-Mail, Angebot, Schulung |
| Formal | Prüfbericht, Stellungnahme, Betroffenen- und Behördenschreiben, Rechtsdokument |

Standardmäßig kommen nur die geänderten Stellen als Vorher/Nachher-Paare zurück, dazu Belege und ein
Kurzaudit. Den ganzen Text gibt es auf Wunsch. Eine übergebene Datei bearbeitet der Skill direkt.

Für deine eigene Stimme füge zwei bis drei Absätze aus einem selbst geschriebenen Text als Probe bei.

Der Skill setzt statt einer Vermutung eine Markierung:

| Markierung | Bedeutung |
|---|---|
| `[RECHTSSTAND PRÜFEN]` | Norm, Frist oder Bezeichnung könnte überholt sein |
| `[FUNDSTELLE NÖTIG]` | Rechtsaussage ohne Norm |
| `[BELEG PRÜFEN]` | Zusage oder Zahl ohne tragenden Beleg |

<a id="wann-hilfreich--und-wann-nicht"></a>

## Grenzen

- Der Skill prüft **nicht**, ob eine Rechtsaussage stimmt. Fachliche Freigabe bleibt bei dir.
- Er kennt den aktuellen Rechtsstand nicht und nennt deshalb keine Fristen oder Beträge von sich aus.
- Kein Detektor-Bypass, keine erfundenen Quellen, Zahlen oder Erfahrungen.
- Das Preflight-Risiko ist eine Qualitätsheuristik, keine Aussage zur Autorenschaft.
- Den optionalen kontrollierten Nachkamm des Satzrhythmus gibt es nur für lockere und sachliche Texte.
  Er sagt vorher, dass Textqualität und Präzision dadurch auch schlechter werden können.

<a id="datenschutz--sicherheit"></a>

## Datenschutz und Sicherheit

| Nutzung | Verlässt der Text den Rechner? |
|---|---|
| Nur die lokalen Prüfskripte | Nein, sie öffnen keine Netzverbindung |
| Skill in Claude Code, Codex oder claude.ai | Ja, der Text geht an den Modellanbieter; es gelten dessen Bedingungen und dein Vertrag |
| Two-Pass-Runner | Ja, zusätzlich entstehen Klartextkopien im Ausgabeordner |

Ersetze Personen- und Kundendaten vor der Eingabe durch Platzhalter. Der Skill erinnert daran, er
anonymisiert aber nicht selbst.

Der Skill gibt nur Lesezugriffe vorab frei. Schreiben und das Ausführen der Prüfskripte bestätigst du
nach den Regeln deiner Umgebung. Ergebnis der Sicherheitsprüfung: [SECURITY.md](SECURITY.md).

## Messen ohne Sprachmodell

Python 3.10 oder neuer genügt:

```bash
python -X utf8 scripts/humanizer_audit.py --file entwurf.md --mode sachlich --format md
python -X utf8 scripts/evidence_lint.py --before-file vorher.md --after-file nachher.md
```

<a id="philosophie"></a>

## Wie der Skill arbeitet

1. **Messen** (Pass 0): Texttyp, Modus, Rhythmus und Preflight-Risiko bestimmen.
2. **Sichern** (Pass 1): Normen, Fakten und Zitate festhalten, auffällige Quellen markieren.
3. **Redigieren und prüfen** (Pass 2–5): Lexik, Struktur und Rhythmus überarbeiten, danach gegen die Anker prüfen.

<details>
<summary><strong>Vollständiges Flussdiagramm ansehen</strong></summary>

```mermaid
flowchart TD
    T([Eingabetext]) --> M["Messen – Pass 0<br/>Rhythmus, Register, Preflight"]
    M --> Z{"Redigieren oder<br/>nur Befunde?"}
    Z -- "nur Befunde" --> AU["Audit-Zweig<br/>alle 72 Muster prüfen"]
    AU --> B([Befundliste, Text bleibt unberührt<br/>auf Wunsch danach: Quellen-Sweep])
    Z -- redigieren --> E["Pass 1 immer: Artefakte und Evidenz prüfen<br/>Fakten sichern, auffällige Quellen markieren"]
    E --> C{"Bearbeitungswürdige<br/>Stilcluster?"}
    C -- nein --> N["Keine weitere Stiländerung<br/>Null-Edit, wenn auch Pass 1 ohne Änderung blieb"]
    N --> A
    C -- ja --> R["Redigieren – Pass 2–4<br/>Lexik, Struktur, Rhythmus"]
    R --> A["Selbst-Audit – Pass 5<br/>Qualität und Stimme"]
    A --> G{"Claim-/Ankerprüfung grün?"}
    G -- nein --> K["Betroffene Änderung korrigieren<br/>oder zurücknehmen"]
    K --> A
    G -- ja --> O([Geänderte Passagen oder Null-Edit + Kurzaudit<br/>Volltext auf Wunsch, danach optional Quellen-Sweep])
```

</details>

## 72 Muster in 10 Kategorien

Den allgemeinen Teil bildet der Katalog aus humanizer-de mit 72 Mustern. Einen Teil davon messen die
Prüfskripte, den Rest beurteilt das Modell im Kontext. Alle Muster und die Linter-Abdeckung stehen in
[docs/muster-katalog.md](docs/muster-katalog.md).

## Dokumentation

| Du möchtest … | Hier geht es weiter |
|---|---|
| die Branchenregeln lesen oder anpassen | [Datenschutz-Profil](references/datenschutz-profil.md) |
| installieren oder aktualisieren | [Installationshilfe](docs/installation.md) |
| Werbetexte stärker bearbeiten | [Benutzung](docs/benutzung.md) |
| Prüfskripte und Two-Pass-Runner nutzen | [Prüfskripte](docs/pruefskripte.md) |
| ein Muster nachschlagen | [72 Muster](docs/muster-katalog.md) · [Katalog mit Beispielen](references/patterns.md) · [Checkliste](assets/checkliste-ki-tells.md) |

Für Assistenten: [Installationsregeln](docs/installation.md#installationsregeln-für-assistenten).

<a id="feedback--beitrag"></a>

## Entwicklung und Verifikation

```bash
make verify
```

Das führt Unit-Tests, Linter-Smoke-Tests, Szenario-Contracts und `git diff --check` aus.
Beiträge: [CONTRIBUTING.md](CONTRIBUTING.md). Release-Regel mit Tag und GitHub Release:
[docs/entwicklung.md](docs/entwicklung.md).

## Was ist neu?

- **1.1.0** - Die Vorher-/Nachher-Prüfung erkennt deutlich mehr verschobene Rechtsaussagen. Im Praxistest
  mit 1.0.0 fielen 9 von 18 absichtlich eingebauten Fehlern nicht auf, darunter ein gekipptes Verbot neben
  einem Normzitat. Neu sind Warnungen für Verneinungen, Einschränkungen, ausgeschriebene Fristen, `kann`,
  vertauschte Rechtsbegriffe und vertauschte Normen sowie eine Leseliste aller geänderten Sätze. Lange Texte
  werden schneller geprüft.

Alle früheren Versionen: [CHANGELOG.md](CHANGELOG.md).

<a id="verwandte-ressourcen"></a>

## Herkunft und Lizenz

humanizer-dsb ist eine Bearbeitung von [humanizer-de](https://github.com/marmbiz/humanizer-de) von
[Martin Moeller](https://martin-moeller.biz), das auf [blader/humanizer](https://github.com/blader/humanizer)
zurückgeht. Der Musterkatalog basiert auf den Wikipedia-Seiten
[Anzeichen für KI-generierte Inhalte](https://de.wikipedia.org/wiki/Wikipedia:Anzeichen_f%C3%BCr_KI-generierte_Inhalte)
und [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing). Die genannten
Urheber haben diese Fassung nicht geprüft oder empfohlen.

Code und eigenes Material stehen unter der [MIT License](LICENSE). Der adaptierte Musterkatalog in
`references/patterns.md` und `docs/muster-katalog.md` steht unter
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Einzelheiten: [NOTICE](NOTICE).

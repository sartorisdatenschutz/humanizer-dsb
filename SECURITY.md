# Sicherheitsrichtlinie

## Sicherheitslücke melden

Bitte keine Sicherheitslücke in einem öffentlichen Issue veröffentlichen. Nutze GitHubs Formular
[Report a vulnerability](https://github.com/sartorisdatenschutz/humanizer-dsb/security/advisories/new).
Das Formular steht nur bereit, wenn „Private vulnerability reporting“ im Repository aktiviert ist.

Beschreibe die betroffene Version, das Verhalten, die Auswirkungen und die kleinsten Schritte zur
Reproduktion. Füge keine echten Personen- oder Kundendaten bei. Lücken, die auch das Original
betreffen, sollten zusätzlich an [humanizer-de](https://github.com/marmbiz/humanizer-de/security) gehen.

## Prüfung vom 17. Dezember 2026

Geprüft wurden alle Python-Skripte, Workflows, Manifeste, das Makefile, SVG-Dateien, versteckte
Unicode-Zeichen und die Skill-Anweisungen auf Basis von humanizer-de 5.28.4. Gefunden wurde kein
Schadcode, kein `eval`/`exec`, kein `shell=True` und kein Netzwerkzugriff der Prüfskripte.

| Schwere | Befund | Stand |
|---|---|---|
| Hoch | Unter Windows suchte `shutil.which` auch im aktuellen Ordner. Eine Datei `hunspell.bat` neben dem geprüften Text wurde ausgeführt. | Behoben: Suche nur in absoluten `PATH`-Einträgen |
| Mittel | Der Skill gab `Bash`, `Write` und `Edit` pauschal vorab frei, obwohl er fremde Texte verarbeitet. | Behoben: nur Lesewerkzeuge vorab frei |
| Mittel | `make lt FILE=…` wertete Make- und Shell-Syntax im Dateinamen aus. | Behoben: Name geht wörtlich über die Umgebung |
| Mittel | Der Faktenschutz übersah geänderte Buchstaben und Gesetze in Artikel-Zitaten und abgeschwächte Pflichten. | Behoben: Norm-Anker und Pflichtwarnungen, erweitert in 1.1.0 |
| Niedrig | Präparierte Texte ab etwa 50 Kilobyte blockierten den Sammelcheck. | Behoben für die gefundenen Fälle |
| Niedrig | GitHub Actions waren nur über verschiebbare Tags eingebunden. | Behoben: Commit-Hashes, `persist-credentials: false` |

Bekannte Restrisiken:

- Der Two-Pass-Runner sendet Text an ein Modell und speichert Klartextkopien im Ausgabeordner.
- `verify_changes.py` kann bei langen, stark repetitiven und geänderten Texten sehr lange rechnen.
- Schutz vor Anweisungen in fremden Texten (Prompt Injection) ist eine Regel für das Modell, keine
  technische Sperre. Die Freigabeabfragen deiner Umgebung bleiben deshalb wichtig.
- `requirements-precise.txt` pinnt Versionen, aber nur das Sprachmodell zusätzlich per Hash.

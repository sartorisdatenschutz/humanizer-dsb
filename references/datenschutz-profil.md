# Datenschutz-Profil

Branchenregeln für Texte externer und interner Datenschutzbeauftragter. Sie gehen den
allgemeinen Stilregeln vor: Eine glattere Formulierung ist nie ein Grund, eine Rechtsaussage
zu verschieben.

Dieses Profil gibt bewusst keine Fristen, Schwellen oder Bußgeldhöhen vor. Solche Werte ändern
sich, und der Skill prüft sie nicht. Stehen sie im Text, sind sie geschützte Anker. Wirken sie
zweifelhaft oder veraltet, markiere sie mit `[RECHTSSTAND PRÜFEN]`, statt sie zu korrigieren.

## Texttyp bestimmt Modus und Eingriffstiefe

| Texttyp | Modus | Eingriff |
|---|---|---|
| LinkedIn, Newsletter | Locker | Stil frei, Rechtsaussagen geschützt |
| Website, Blog, E-Mail, Angebot | Sachlich | Stil frei, Rechtsaussagen geschützt |
| Schulung, Merkblatt, Handreichung | Sachlich | kurze Sätze und klare Handlungsanweisungen; Pflicht und Empfehlung getrennt halten |
| Prüfbericht, Tätigkeitsbericht, Stellungnahme | Formal | nur klare KI-Muster; Befund, Bewertung und Empfehlung nicht vermischen |
| Antwort an Betroffene, Schreiben an Aufsichtsbehörden | Formal | nur Artefakte und Markierungen; Änderungen einzeln vorlegen |
| Datenschutzerklärung, Einwilligungstext, AVV, TOM, VVT, DSFA, Betriebsvereinbarung | Formal | **nur Audit**; Umformulierung nur auf ausdrücklichen Wunsch und Stelle für Stelle |

Passt ein Text in zwei Zeilen, gilt die strengere.

## Begriffe, die nicht getauscht werden

Synonymvariation (Muster 60) und Vereinfachung enden an diesen Begriffen. Wiederholung ist hier
Präzision.

| Nicht gleichsetzen | Grund |
|---|---|
| Verantwortlicher / Auftragsverarbeiter / gemeinsam Verantwortliche | verschiedene Rollen und Pflichten |
| Datenschutzbeauftragter / Verantwortlicher | Der DSB berät und überwacht; verantwortlich bleibt die Stelle |
| anonymisiert / pseudonymisiert | Pseudonymisierte Daten können personenbezogen bleiben |
| Einwilligung / Zustimmung / Vertrag / berechtigtes Interesse | verschiedene Rechtsgrundlagen oder gar keine |
| personenbezogene Daten / besondere Kategorien personenbezogener Daten / „sensible Daten“ | der letzte Ausdruck ist kein Begriff der DSGVO |
| Löschung / Einschränkung der Verarbeitung / Sperrung | verschiedene Rechtsfolgen |
| Auskunft / Information / Datenkopie | verschiedene Ansprüche |
| Verletzung des Schutzes personenbezogener Daten / IT-Sicherheitsvorfall | nicht jeder Vorfall ist beides |
| Datenschutz / Datensicherheit / Informationssicherheit | verschiedene Schutzziele |
| betroffene Person / Kunde / Nutzer | der Kreis der Betroffenen ist oft weiter |

In lockeren Texten darf „Datenpanne“ stehen, wenn der Autor es so schreibt. Führe es nicht ein.

## Verbindlichkeit

Modalverben tragen die Rechtsaussage. Ändere sie nie aus Stilgründen:

- `muss`, `ist verpflichtet`, `hat zu` ≠ `sollte`, `empfiehlt sich`
- `darf nicht`, `ist unzulässig` ≠ `sollte vermieden werden`
- `kann`, `darf` ≠ `muss`
- `unverzüglich` ≠ `zeitnah`, `schnell`, `sofort`
- `in der Regel`, `grundsätzlich`, `soweit`, `es sei denn`, `insbesondere` sind Einschränkungen, keine Füllwörter
- `voraussichtlich`, `nach derzeitigem Stand`, `nach unserer Auffassung` kennzeichnen eine Bewertung

`evidence_lint.py` meldet verlorene Pflichtwörter (`obligation_weakened`), geänderte Verneinungen,
Einschränkungen, Fristen und `kann`-Aussagen, vertauschte Rechtsbegriffe (`legal_term_changed`) und
verschobene Normen (`norm_moved`). Dazu listet `sentence_changed` je geändertem Satz die verlorenen und
neuen Wörter auf. Gehe diese Liste vollständig durch und stelle die alte Aussage wieder her, wo ein Wort
die Rechtsfolge, den Kreis der Betroffenen oder die Bedingung verschiebt. Prüfe jeden Fund am Satz: Die Floskel „es muss beachtet werden, dass“ darf weg, die Pflicht dahinter nicht.

Auch die Unterscheidung zwischen Gesetz, Rechtsprechung, Behördenauffassung (etwa DSK oder EDSA)
und eigener Empfehlung bleibt erhalten. „Die DSK empfiehlt“ wird nicht zu „vorgeschrieben ist“.

## Fundstellen

Normzitate, Erwägungsgründe, Aktenzeichen und ECLI bleiben vollständig, also mit Absatz, Satz,
Nummer, Buchstabe und Gesetz. Die ausgeschriebene und die abgekürzte Form gelten dem Linter als
derselbe Anker, trotzdem nur angleichen, wenn der Text selbst uneinheitlich zitiert.

Ergänze keine Fundstelle aus dem Gedächtnis, auch keine naheliegende. Fehlt sie, markiere
`[FUNDSTELLE NÖTIG]`.

## Typische KI-Muster der Branche

| Muster | Beispiel | Aktion |
|---|---|---|
| Ernst-nehmen-Floskel | „Der Schutz Ihrer Daten liegt uns am Herzen.“ | Streichen oder durch eine konkrete, belegte Maßnahme aus dem Text ersetzen |
| Digitalisierungs-Auftakt | „In Zeiten der Digitalisierung wird Datenschutz immer wichtiger.“ | Streichen; mit dem Anlass des Textes beginnen |
| Aphorismus | „Datenschutz ist mehr als eine lästige Pflicht.“ | Durch die gemeinte Aussage ersetzen (Muster 56) |
| Bußgeld-Drohkulisse | „Es drohen empfindliche Bußgelder.“ | Streichen, wenn der Satz nur Druck erzeugt; konkrete Beträge und Normen stehen lassen |
| Absolute Zusage | „100 % DSGVO-konform“, „garantiert rechtssicher“ | Nie verstärken; `[BELEG PRÜFEN]` setzen und eine belegbare Fassung vorschlagen |
| Leere Maßnahmenliste | „geeignete technische und organisatorische Maßnahmen“ ohne eine einzige | In Werbe- und Infotexten konkretisieren, wenn der Text es hergibt, sonst `[KONKRETION NÖTIG]`; als Normwortlaut stehen lassen |
| Scheinsicherheit | „So sind Sie auf der sicheren Seite.“ | Streichen oder die konkrete Folge nennen |

Der Wortlaut des Gesetzes ist kein KI-Muster. „Geeignete technische und organisatorische
Maßnahmen“, „dem Risiko angemessenes Schutzniveau“, „gewährleisten“ und Nominalstil in
Vertragstexten sind Fehlalarme, solange sie eine Norm wiedergeben.

## Überholte Bezeichnungen

`datenschutz_lint.py` meldet Namen wie TTDSG, TMG, Privacy Shield oder Auftragsdatenverarbeitung.
Ein Treffer heißt „prüfen“: In Rückblicken, Urteilen und Altverträgen kann der alte Name richtig
sein. Setze `[RECHTSSTAND PRÜFEN]` und nenne den Verdacht im Kurzaudit. Ersetze nichts selbst,
weil sich mit dem Namen auch Paragrafen und Inhalt geändert haben können.

## Vertraulichkeit

Datenschutzbeauftragte unterliegen Geheimhaltungspflichten. Kundentexte enthalten oft Namen,
Vorfälle oder Schwachstellen. Deshalb gilt:

- Enthält der Auftrag erkennbar echte Personen- oder Mandantendaten, weise einmal kurz darauf hin
  und schlage Platzhalter wie `[PERSON 1]` oder `[MANDANT]` vor. Arbeite danach weiter, wenn der
  Nutzer das will.
- Temporäre Dateien nur im Temp-Verzeichnis der Sitzung anlegen und nach dem Lauf löschen.
- Keine Namen, Kundenbezeichnungen oder Vorfalldetails in Websuchen, URLs oder an Online-Dienste
  geben. Der Quellen-Sweep sucht nur nach Normen, Aktenzeichen und Titeln.
- Den Two-Pass-Runner mit vertraulichem Text nur nach ausdrücklicher Zustimmung starten: Er ruft
  das Modell erneut auf und legt Klartextkopien im Ausgabeordner ab.
- In `.humanizer/profile.json` stehen nur Stilregeln, niemals Kundeninhalte.

## Grenze

Der Skill redigiert. Er ersetzt weder Rechtsprüfung noch fachliche Freigabe, und ein sauberer
Lauf sagt nichts über die rechtliche Richtigkeit des Textes.

---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 17
subsystem: testing
tags: [fremdmodell, gegenprobe, prompt, json-schema, urllib, allowlist, datenschutz, sha256, wiedergabe, kosten]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "ci/corpus/local_manifest.json mit public, personal_data, derivative_may_be_published, verbatim_share und sha256 je Dokument (04-16); der volle Testsatz in drei Sprachen mit Gold durch Konstruktion (04-09, 04-12); ci/fetch_corpus.py als Muster fuer Opener, Allowlist und exit 2 (02-24)"
provides:
  - "ci/annotate/prompts/holdout.v1.txt: der unveraenderliche Prompt v1, sha256 im Test gepinnt"
  - "ci/annotate/schema.json: die Antwortform beider Modelle, Pflichtfelder gesetzt, zusaetzliche Felder verboten"
  - "ci/annotate/ask_models.py: Tor, Anfragekoerper, Stueckelung, Artefakte, SHA256SUMS, replay() und Kostenanzeige, Standardbibliothek"
  - "ci/annotate/merge.py: Gold-Kandidaten, Konfliktliste, Uebereinstimmungsrate je Kategorie mit Warnhinweis, Aggregat- und Owner-Fassung"
  - "backend/tests/test_ci_annotate.py: 72 Tests, eingesetzter Opener, zwei eingefrorene Beispielantworten, kein echter Aufruf"
affects: [04-19, 04-20, 04-21, 04-22]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Ein Tor, das eine Rechtsaussage traegt, rechnet sie aus ihren Eingaengen nach, statt dem gespeicherten Flag zu glauben: ein Flag ist das Ergebnis eines frueheren Laufs, kein Beleg fuer den heutigen Stand"
    - "Fail closed vor dem ersten Byte: das Tor laeuft ueber den ganzen Satz, bevor ein Aufruf hinausgeht, und ein einziges gesperrtes Dokument haelt alles an"
    - "Reproduzierbarkeit ueber das eingefrorene Artefakt statt ueber den erneuten Aufruf; request.json traegt deshalb keinen Zeitstempel und ist zwischen zwei gleichen Laeufen byteweise gleich"
    - "Zwei Ausgaben je Auswertung: eine Aggregatfassung ohne Spannentext fuer das Lauf-Log und eine volle Vorlage, die lokal bleibt"
    - "Ein hoher Messwert kann das Warnzeichen sein: eine Uebereinstimmung nahe 100 Prozent in einer als schwierig GEMESSENEN Kategorie wird als Warnung gemeldet, nicht als Guetesiegel"

key-files:
  created:
    - ci/annotate/prompts/holdout.v1.txt
    - ci/annotate/schema.json
    - ci/annotate/ask_models.py
    - ci/annotate/merge.py
    - backend/tests/test_ci_annotate.py
    - backend/tests/fixtures/annotate/response.gemini-3.1-pro-preview.json
    - backend/tests/fixtures/annotate/response.gpt-6.1-sol.json
  modified: []

key-decisions:
  - "Das Tor liest nicht nur public und personal_data, sondern rechnet die Regel aus Plan 04-09 aus personal_data, derivative_may_be_published und dem gemessenen verbatim_share NACH und verlangt, dass das gespeicherte Flag damit uebereinstimmt; sonst behauptete es eine Rechtsaussage, die es nicht prueft"
  - "Ein gesperrtes Dokument haelt den GANZEN Lauf an, bevor ein Byte hinausgeht; der Plan erwartete neun versandte Dokumente und einen Abbruch beim zehnten, und das waere das weitere Tor gewesen"
  - "Der Laufordner wird als Argument genannt und ein Pfad innerhalb dieses Baums wird abgewiesen, statt ci/annotate/runs/ als Vorgabe zu nehmen: Modellantworten werden nie als Datensatz aufgehoben"
  - "Der sha256 des Prompts steht in request.json und NICHT im HTTP-Koerper; ein unbekanntes Feld wuerde eine strenge API abweisen, und der Beleg gehoert ohnehin ins Artefakt"
  - "response.<modell>.<dok>.<nr>.json statt der Form aus Muster 9: mit Stueckelung gibt es mehr als eine Rohantwort je Dokument, und eine Rohantwort bleibt eine Datei"
  - "Fuer PDF bringt das Modul keinen Leser mit und sagt das; ci/pdf_text.py wird in Plan 04-20 als reader hereingereicht, statt hier eine Dokumentbibliothek zu importieren"
  - "Die Hausregel zu den Auszeichnungen steht im Modulkopf, aber ausdruecklich NICHT als Wiedergabe fremder Nutzungsbedingungen: die sind in diesem Plan nicht gelesen worden"

patterns-established:
  - "Eine uebergebene Zahl wird nachgemessen, bevor sie in den Code wandert: der Befund aus 04-16 nannte 131 Zeilen, gemessen sind 144, und 131 ist die Zahl einer anderen Spalte"
  - "Zwei unabhaengige Zaehlverfahren ueber dasselbe Manifest (JSON-Parsen und plain grep), damit das Ergebnis nicht das Verfahren misst"
  - "Jede Behauptung ueber eine fremde Schnittstelle, die ohne Schluessel nicht pruefbar ist, wird im Quelltext als ungemessen gekennzeichnet statt stillschweigend als Tatsache gefuehrt"

# REL-01 traegt dieser Plan mit, abgehakt ist es nicht: die Geschwisterplaene
# derselben Phase tragen dasselbe Requirement.
requirements-carried: [REL-01]
requirements-completed: []

coverage:
  - id: D1
    description: "Prompt v1 und Antwortschema sind festgeschrieben, gehasht und gegen die im Testsatz gemessenen Kategorien gehalten"
    requirement: "REL-01"
    verification:
      - kind: unit
        ref: "backend/tests/test_ci_annotate.py -k prompt (7 Faelle)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Das Tor vor dem Versand prueft public, personal_data, die nachgerechnete Regel und den sha256 je Dokument und bricht bei einem fehlenden Feld ab"
    requirement: "REL-01"
    verification:
      - kind: unit
        ref: "backend/tests/test_ci_annotate.py::test_the_gate_restates_the_public_rule_instead_of_trusting_the_flag"
        status: pass
      - kind: unit
        ref: "backend/tests/test_ci_annotate.py::test_one_of_ten_that_may_not_leave_stops_the_whole_run_before_any_call"
        status: pass
    human_judgment: false
  - id: D3
    description: "Der Lauf schreibt vollstaendige Artefakte mit SHA256SUMS und ist ueber replay() ohne Netz wiedergebbar"
    requirement: "REL-01"
    verification:
      - kind: unit
        ref: "backend/tests/test_ci_annotate.py -k 'artefact or replay or sums' (5 Faelle)"
        status: pass
    human_judgment: false
  - id: D4
    description: "Die Kostenanzeige steht vor dem ersten Aufruf und trifft die Zahl aus Plan 04-08 (7,20 $ je Durchlauf)"
    requirement: "REL-01"
    verification:
      - kind: unit
        ref: "backend/tests/test_ci_annotate.py::test_the_cost_of_a_full_run_is_the_number_of_plan_04_08"
        status: pass
    human_judgment: false
  - id: D5
    description: "Die Zusammenfuehrung liefert Gold-Kandidaten, Konfliktliste und Uebereinstimmungsrate je Kategorie mit Warnhinweis"
    requirement: "REL-01"
    verification:
      - kind: unit
        ref: "backend/tests/test_ci_annotate.py -k 'merge or agreement or candidate or conflict or gold or weakness' (10 Faelle)"
        status: pass
    human_judgment: false
  - id: D6
    description: "Der Anfragekoerper und die Antwortform beider Anbieter-APIs treffen die echten Schnittstellen"
    requirement: "REL-01"
    verification: []
    human_judgment: true
    rationale: "Ohne Schluessel geht kein Aufruf hinaus (D-04-05, Plan 04-19), und die Anbieterunterlagen wurden in diesem Plan nicht abgerufen. Die Form ist aus der Recherche uebernommen und als ungemessen gekennzeichnet; belegen laesst sie sich erst mit dem ersten echten Aufruf in Plan 04-20."

# Metrics
duration: ~2h
completed: 2026-12-22
status: complete
actuals:
  tokens: 26000
  tasks: 3
  commits: 3
  plan_head_before: 4d293f31c204a606a8a14f1d6255077fca2a0d1b
  plan_head_after: 67423c06af42dfb13ec51b5adb4aa3a034e2102b
---

# Phase 04 Plan 17: Fremdmodell-Lauf, vollständig gebaut und trocken belegt

**Der ganze reproduzierbare Teil des Fremdmodell-Laufs steht: festgeschriebener Prompt, Antwortschema, zwei urllib-Aufrufe mit Hostgrenze, ein Tor, das die Rechtsaussage hinter `public` nachrechnet statt sie zu glauben, eingefrorene Artefakte mit Wiedergabemodus und eine Kostenanzeige, die die 7,20 $ aus Plan 04-08 auf den Cent trifft, belegt in 72 Tests ohne einen einzigen echten Aufruf.**

## Performance

- **Duration:** rund 2 Stunden
- **Tasks:** 3 von 3
- **Commits:** 3 (eine je Aufgabe); der Dokumentations-Commit dieser Datei kommt danach
- **Dateien:** 7 neu, 0 geändert, 2563 Zeilen

## Accomplishments

### Aufgabe 1: Prompt v1 und Schema festgeschrieben (`77f709e`)

`ci/annotate/prompts/holdout.v1.txt` folgt dem Gerüst der Recherche, ist deutsch, nennt aber die Sprache des Dokuments über genau einen Platzhalter (`{language}` für Deutsch, Englisch, Französisch). Er verlangt je Vorkommen die wörtliche Zeichenkette, die Kategorie aus der festen Liste und die 20 Zeichen linken Kontext, und er verbietet Positionen, Zeichenoffsets, Zusammenfassung und Erklärung ausdrücklich.

- **Unveränderlich, und zwar gemessen.** Sein sha256 `d342eb06…918a4a` steht als Zahl im Test. Eine Änderung an v1 macht ihn rot; der Weg ist `holdout.v2.txt`.
- **Die Kategorienliste wird nicht gegen sich selbst geprüft.** Prompt und Schema werden gegen die Kategorien gehalten, die im Testsatz wirklich gezählt wurden: die Schlüssel aller `gold_counts` über alle 380 Zeilen von `local_manifest.json`. Gemessen sind es genau die zwölf, die beide Dateien nennen.
- **Echte Umlaute.** Der Prompt ist Prosa an ein Sprachmodell, das deutsche Behördentexte lesen soll; eine ASCII-Schreibweise wäre dort derselbe Fehler, den der Erzeuger in den Dokumenten als Falle meldet. Ein Test hält das fest (`ausschliesslich`, `natuerliche`, `oeffentlichen`, `fuer` dürfen nicht vorkommen, `ö ü ä ß` müssen).

Das Schema setzt beide Pflichtfeldsätze und verbietet zusätzliche Felder auf beiden Ebenen; eine Gegenkontrolle auf einer Kopie ohne `additionalProperties: false` fällt auf.

### Aufgabe 2: Abrufskript mit Tor, Artefakten und Wiedergabe (`be021d3`)

`ci/annotate/ask_models.py`, Standardbibliothek, kein Produktimport, keine Dokumentbibliothek. Tests zuerst: 46 rote Fälle vor der ersten Zeile Umsetzung.

- **Das Tor.** Je Datei die Manifestzeile, dann `personal_data` in `{none, officials_only}`, dann `public`, dann die nachgerechnete Regel, dann der sha256 der Datei. Ein fehlendes Feld ist ein Abbruch und gilt nie als `none`; eine Datei ohne Manifestzeile wird nie versandt.
- **Zwei Hosts und nichts daneben.** `generativelanguage.googleapis.com` und `api.openai.com`, https auf Port 443, kein Benutzerteil, Weiterleitungen werden mitgeprüft. Vor dem ersten Aufruf wird außerdem jedes Modellziel gegen die Allowlist gehalten, nicht erst beim Senden.
- **Schlüssel nur aus der Umgebung.** Fehlt einer, bricht der Lauf ab und sagt, dass die Schlüsselhaltung die offene Owner-Frage aus Plan 04-19 ist. Ein Test setzt einen Wert, der nie erscheinen darf, und sucht ihn danach in `stdout`, `stderr` und in jeder geschriebenen Datei: er steht nur im Kopf der Anfrage.
- **Stückelung mit 400 Zeichen Überlappung.** Belegt mit zwei Tests: eine Spanne, die Stück eins zerschneidet, steht ganz in Stück zwei; eine Spanne mitten in der Überlappung steht in beiden Stücken und wird trotzdem genau einmal gezählt, weil die Stelle im GANZEN Text der Schlüssel ist.
- **Abschneiden ist ein Fehlschlag.** Drei Prüfungen, jede für sich ausreichend: ein Stück über der Zeichengrenze geht gar nicht erst hinaus, eine Antwort, die nicht als JSON aufgeht, bricht ab, und `finish_reason` ungleich dem Erfolgswert oder `truncated: true` ebenfalls. In keinem dieser Fälle entsteht ein Laufordner.
- **Artefakte und Wiedergabe.** `request.json`, `prompt.v1.txt`, je Antwort eine Datei, `SHA256SUMS`. Ein nachträglich geändertes Antwortdokument fällt auf, und `replay()` prüft erst die Summen, dann den sha256 jedes Dokuments gegen `request.json`, und rechnet erst dann die Spannen; zweimal wiedergegeben ergibt dasselbe, ohne dass je ein Opener im Spiel war.
- **Die lokale Suche.** Die Zeichenkette aus der Antwort wird im Dokument exakt gesucht, der Kontext löst die Mehrdeutigkeit. Nicht gefunden, nicht aufgelöst oder eine Kategorie außerhalb der Liste zählen als Widerspruch, nie als Treffer.

### Aufgabe 3: Zusammenführung, Konfliktliste und Gütemaß (`67423c0`)

`ci/annotate/merge.py`, reine Rechnung, keine Datei, kein Netz. Tests zuerst: 10 rote Fälle.

- Beide Modelle einig ergibt einen Gold-Kandidaten mit beiden Belegen; nur eines oder zwei verschiedene Kategorien ergeben eine Zeile der Konfliktliste mit Dokument, Kategorie, Kontext und Modellnamen.
- Eine Stelle, die das Konstruktionsgold schon kennt, gilt als **bestätigt** und nicht als neuer Kandidat, und zwar über **Überlappung** derselben Kategorie: ein Modell, das "Frau Anna Beispiel" nennt, wo das Gold "Anna Beispiel" führt, bestätigt dieselbe Stelle und erfindet keine zweite.
- Eine Gold-Spanne, die keines der Modelle nennt, **bleibt Gold**. Die Modelle sind Gegenprobe, nicht Quelle.
- Die Übereinstimmungsrate steht je Kategorie, mit Zustand `zu_wenig` unter 30 Nennungen wie in `ci/eval/metrics.py`. In den vom Spike als schwierig **gemessenen** Kategorien (PERSON: Initialen 22 von 30, DATE_OF_BIRTH: 13 von 86 ohne Kontextwort) trägt eine Rate ab 95 Prozent einen Warnhinweis, der genau diese Zahl nennt.

## Task Commits

1. **Task 1: Prompt v1, Schema und Anfragekoerper** - `77f709e` (feat)
2. **Task 2: Abrufskript mit Wiedergabemodus** - `be021d3` (feat, TDD: rot vor grün in derselben Abfolge gemessen)
3. **Task 3: Zusammenfuehrung, Konfliktliste und Guetemass** - `67423c0` (feat, TDD)

## Was gemessen wurde

| Messung | Ergebnis |
|---|---|
| `tests/test_ci_annotate.py` | 72 passed, 0 failed |
| Vollsuite `cd backend && uv run pytest -q` | **4084 passed, 304 skipped, 0 failed**, exit 0, 223,58 s |
| Grundlinie desselben Baums ohne diese Datei | 4012 passed, 304 skipped, 0 failed, exit 0, 222,61 s (Differenz dieses Plans: +72 Passes, +0 Skips) |
| `ruff check --no-cache ../ci tests` | All checks passed |
| `ruff format --check --no-cache ../ci tests` | 197 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest pyright` | 0 errors, 0 warnings |
| `vulture` | exit 0, keine Fundstelle |
| Kostenrechnung gegen Plan 04-08 | 120 Dokumente zu je 16.000 Zeichen: 480.000 Eingabe- und 240.000 Ausgabe-Token je Modell, Gemini 3,84 $, GPT 3,36 $, **zusammen 7,20 $** |

### Gegenkontrollen (keine mit dem Muster der Umsetzung)

1. **Prompt-Tor.** Eine Kategorie aus `holdout.v1.txt` entfernt: drei Tore werden rot (gepinnter sha256, Kategorienabgleich gegen das Manifest, Gleichstand von Prompt und Schema). Datei zurückgespielt, sha256 wieder der gepinnte.
2. **Überlappungsregel.** `_overlaps` in `merge.py` auf `return False` gesetzt: zwei Tests werden rot (Bestätigung durch das Gold, geteilte Schwäche beider Modelle). Datei zurückgespielt, alles wieder grün.
3. **Manifestzahlen mit zwei Verfahren.** Einmal über `json.load` und Feldzählung, einmal über `grep -c` auf dem Rohtext. Beide Male: 144 × `derivative_may_be_published: false`, 236 × true, 380 × `public: true`, 0 × `public: false`, 380 × `verbatim_share: 0.0`, 131 × `structure_source: "self_written"`, 380 × `personal_data: "none"`.
4. **Schema-Tor.** `additionalProperties` aus einer Kopie entfernt: die Prüfung meldet genau eine Stelle.
5. **Eigener Leser.** Ein echtes `.docx`, mit `zipfile` gebaut: der Text steht darin, `docProps` bleibt draußen, und ein Format ohne Leser wird benannt statt geraten.

## Der Befund aus 04-16, selbst nachgemessen

Der Auftrag nannte "131 Zeilen mit `derivative_may_be_published` auf falsch". **Das stimmt nicht.** Gemessen mit zwei unabhängigen Verfahren:

- `derivative_may_be_published: false`: **144** Zeilen, nicht 131.
- **131** ist die Zahl der Zeilen mit `structure_source: "self_written"`, also die selbst verfassten Strukturen. Die beiden Spalten hängen zusammen, sind aber nicht dieselbe: `_flag_of` in `build_testset.py` gibt für eine selbst verfasste Struktur `True` zurück ("niemand verbietet die Veröffentlichung der eigenen Struktur"), die 131 sind also eine echte Teilmenge der 236 mit `true`. Die 144 mit `false` sind sämtlich Echtstrukturen, deren Quelllizenz die Veröffentlichung eines Derivats nicht trägt (104 im Entwicklungsteil, 40 im Holdout).

**Der Zusammenhang selbst stimmt, und zwar genau so, wie der Auftrag ihn beschreibt.** `build_testset._public` lautet gemessen:

```python
return personal in ("none", "officials_only") and (allowed or share == 0.0)
```

Alle 380 Zeilen tragen `personal_data: "none"` und `verbatim_share: 0.0`, und für die 144 Zeilen mit `derivative_may_be_published: false` trägt **allein** der gemessene wörtliche Anteil von 0,0 die Öffentlichkeit. Steigt er in einem späteren Lauf, kippen genau diese 144 Zeilen.

**Folge für das Tor dieses Plans.** `ask_models.gate()` liest nicht nur `public`, sondern rechnet die Regel aus `personal_data`, `derivative_may_be_published` und `verbatim_share` nach und verlangt, dass das gespeicherte Flag damit übereinstimmt. Ein stehengebliebenes `public: true` neben einem neu gemessenen `verbatim_share: 0.2` fällt damit auf, statt still zu gelten. Der Test dazu führt beide Fälle vor und nennt die gemessene 144 als Zahl.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Das Tor rechnet `public` nach, statt es zu glauben**
- **Found during:** Aufgabe 2
- **Issue:** Der Plan verlangte vom Tor nur `public` und `personal_data`. Für 144 der 380 Zeilen trägt `public` aber keine Lizenzaussage, sondern allein den gemessenen `verbatim_share` von 0,0. Ein Tor auf dem Flag allein behauptete eine Rechtsaussage, die es nicht prüft.
- **Fix:** `GATE_FIELDS` umfasst zusätzlich `derivative_may_be_published`, `verbatim_share` und `source_id`; `public_by_the_rule()` rechnet die Regel aus Plan 04-09 nach und das Tor verlangt Übereinstimmung.
- **Files modified:** `ci/annotate/ask_models.py`, `backend/tests/test_ci_annotate.py`
- **Verification:** zwei Tests, einer gegen eine gebaute Zeile und einer gegen alle 380 Zeilen des echten Manifests
- **Committed in:** `be021d3`

**2. [Rule 2 - Missing Critical] Fail closed vor dem ersten Byte statt Abbruch mitten im Lauf**
- **Found during:** Aufgabe 2
- **Issue:** Der Plan erwartete bei zehn Dokumenten, von denen eines gesperrt ist, "genau neun versandt und Abbruch beim zehnten". Dann wären neun Dokumente samt ihren Kosten schon draußen, und die vorgeschriebene Kostenanzeige vor dem Lauf wäre eine Zahl über einen Satz, den es so nie gab.
- **Fix:** Das Tor läuft über den ganzen Satz, bevor der erste Aufruf hinausgeht; ein einziges gesperrtes Dokument hält alles an. Gemessen: null Aufrufe, neun `ANNOTATE-GATE`-Zeilen, dann der Abbruch, und keine Kostenzeile.
- **Files modified:** `ci/annotate/ask_models.py`, `backend/tests/test_ci_annotate.py`
- **Verification:** `test_one_of_ten_that_may_not_leave_stops_the_whole_run_before_any_call`, Begründung im Docstring des Tests
- **Committed in:** `be021d3`

**3. [Rule 3 - Blocking] Die Testdatei entstand schon in Aufgabe 1**
- **Found during:** Aufgabe 1
- **Issue:** Der Plan nennt in Aufgabe 1 nur zwei Dateien, verlangt als `verify` aber `pytest tests/test_ci_annotate.py -k prompt`. Ohne die Testdatei ist die Aufgabe nicht prüfbar.
- **Fix:** `backend/tests/test_ci_annotate.py` entstand mit den Prompt- und Schematests in Aufgabe 1 und wuchs in den Aufgaben 2 und 3.
- **Committed in:** `77f709e`

### Abweichungen von der Artefaktform (dokumentiert, nicht stillschweigend)

**4. Antwortdateien tragen die Stücknummer.** `response.<modell>.<dok>.<nr>.json` statt `response.<modell>.<dok>.json` aus Muster 9. Mit Stückelung gibt es mehr als eine Rohantwort je Dokument; eine Rohantwort bleibt so eine Datei und wird nicht in ein Sammelgefäß umgeschrieben. `request.json` nennt je Dokument die Stückzahl, damit `replay()` weiß, was es sucht.

**5. Der Laufordner wird genannt, nicht vorgegeben.** Plan und Recherche nennen `ci/annotate/runs/<datum>/` als Artefaktform und sagen im selben Absatz, der Ordner liege **nicht** im Repo. Beides zugleich geht nicht. Umgesetzt: der Ordner ist das zweite Argument, und ein Pfad innerhalb dieses Baums wird abgewiesen, bevor ein Aufruf hinausgeht (eigener Test). Plan 04-20 hält nur seinen Hash im Repo fest, so wie dort vorgesehen.

**6. Der Prompt-Hash steht in `request.json`, nicht im HTTP-Körper.** Der Plan sagt "der Anfragekoerper enthaelt Modell-Id, Parameter, Schema und den Prompt-Hash", die Artefaktform nennt denselben Hash für `request.json`. Ein unbekanntes Feld im HTTP-Körper würde eine strenge API abweisen, und als Beleg gehört der Hash ohnehin ins eingefrorene Artefakt. Der HTTP-Körper trägt Modell-Id, Parameter, Schema und den Prompt im Wortlaut und ist byteweise reproduzierbar; `request.json` trägt zusätzlich den sha256 jedes Körpers.

---

**Total deviations:** 3 auto-fixed (2 missing critical, 1 blocking) und 3 dokumentierte Abweichungen von der Artefaktform.
**Impact on plan:** Beide "missing critical" machen das Tor enger, nicht weiter. Kein Umfangszuwachs: es sind dieselben Dateien, dieselben Aufgaben.

## Was NICHT belegt ist (ausdrücklich, nicht versteckt)

Diese Punkte sind im Quelltext gekennzeichnet und gehören in die Entscheidungsvorlage von Plan 04-19 beziehungsweise in den echten Lauf von 04-20:

1. **Die Antwortform beider APIs ist nicht gemessen.** Ohne Schlüssel geht kein Aufruf hinaus, und die Unterlagen der beiden Anbieter wurden in diesem Plan nicht abgerufen. `body()` und `answer_of()` setzen die Form aus der Recherche an (Gemini: `candidates[0].finishReason` gleich `STOP`, Text in `content.parts`; OpenAI: `status` gleich `completed`, Text in `output[].content[].text`). Fällt sie anders aus, fällt der Leser auf, statt still durchzugehen, aber *belegt* ist sie erst mit dem ersten echten Aufruf.
2. **Ob beide Anbieter das Schema in dieser Gestalt annehmen, ist ungeprüft.** Deshalb trägt das Schema nur breit unterstützte Schlüsselwörter (`type`, `properties`, `required`, `additionalProperties`, `enum`, `items`); die Längengrenze des linken Kontexts wird lokal durchgesetzt, nicht über das Schema.
3. **`OUTPUT_TOKENS_PER_DOCUMENT = 2000` ist eine Annahme der Recherche**, keine Messung. Die Eingabeseite der Kostenrechnung ist aus dem echten Zeichenumfang gerechnet, die Ausgabeseite nicht; beides steht so im Quelltext. Der Gemini-Preis (2 $ / 12 $) stammt laut Recherche nur von Aggregatoren (LOW).
4. **"Geprüfte Nutzungsbedingungen beider Anbieter" (D-04-05) hat in dieser Phase keinen Beleg.** Keine Zusammenfassung von 04-01 bis 04-16 zitiert sie, und die Quellenliste der Recherche führt nur Preis- und Modellseiten. Der Modulkopf von `merge.py` nennt die Regel ("ausschließlich der Messung, nie als Trainingsdaten") deshalb als **Hausregel dieses Projekts** und sagt ausdrücklich, dass die Bedingungsseiten in Plan 04-17 **nicht gelesen** wurden. Wer sie als Rechtsaussage braucht, liest sie vor dem ersten echten Aufruf und zitiert sie mit Abrufdatum, so wie Plan 04-05 es für jede Dokumentquelle gemacht hat. Ein Test hält diesen Satz im Modulkopf fest.
5. **Die Überlappung von 400 Zeichen ist eine Schranke, keine Messung am Gold.** Sie folgt aus der längsten Form der Kategorienliste (IBAN, nach ISO 13616 höchstens 34 Zeichen) plus 20 Zeichen Kontext; `gold.jsonl` liegt nicht im Repository, eine Messung der tatsächlich längsten Gold-Spanne war hier also nicht möglich. Das steht als Kommentar an der Konstante.

## Known Stubs

| Stelle | Datei | Grund und wer es auflöst |
|---|---|---|
| Kein PDF-Leser | `ci/annotate/ask_models.py`, `document_text()` | Für `.docx` und `.odt` liest das Modul selbst (zipfile plus Auszeichnungswäsche). Für `.pdf` bringt die Standardbibliothek keinen Leser, und eine Dokumentbibliothek darf dieses Paket nicht importieren. Statt zu raten, weist die Funktion das Format ab und nennt Plan 04-20, der `ci/pdf_text.py` als `reader` hereinreicht. Es ist kein stiller Platzhalter: ein PDF-Dokument im Satz bricht den Lauf hörbar ab. |

Der Holdout-Satz enthält `pdf_text` und `pdf_scan`, also wird Plan 04-20 diesen Leser zwingend brauchen. Vermerkt in `.planning/WINDOWS.md`.

## Issues Encountered

- **`ruff format` hat Prompt und Schema nicht berührt, wohl aber beide Python-Dateien**, nachdem der sha256 des Prompts schon gepinnt war. Da nur `.py` betroffen war, blieb der Pin gültig; geprüft, nicht angenommen.
- **Der Platzhalter im Prompt wird mit `str.replace` ersetzt, nicht mit `str.format`.** Der Prompt enthält geschweifte Klammern als Teil seiner JSON-Anweisung; `format` würde daran scheitern.
- **Die Skip-Zahl der Vollsuite liegt mit 304 über den 295 der Übergabe.** Statt das zu vermuten, wurde die Grundlinie auf genau diesem Arbeitsbaum gemessen: `uv run pytest -q --ignore=tests/test_ci_annotate.py` ergibt **4012 passed, 304 skipped, 0 failed** (exit 0, 222,61 s). Mit dieser Datei sind es 4084 passed, 304 skipped. Die Differenz dieses Plans ist also **genau +72 Passes und +0 Skips**; die Abweichung von 295 auf 304 Skips gegenüber der Übergabezahl stammt **nicht** aus diesem Plan und lag schon vorher auf diesem Baum. Sie gehört geklärt, bevor sie jemand als Rückschritt liest: 4019 und 295 wurden offenbar in einer anderen Umgebung gemessen (die Marker `container` und `linux` überspringen je nach Maschine).

## Blocker, die dieser Plan nicht berührt

- **Acrobat Pro** (Z19, Z20, Z05, Pläne 04-13 und 04-15): dieser Plan legt keine Zoo-Klasse an und berührt keine der drei offenen Zellen.
- **`fra.traineddata`**: dieser Plan ruft keine Texterkennung auf und baut kein Dokument. Die Vollsuite lief mit der jetzt vorhandenen Sprachdatei grün.

## Next Phase Readiness

- **Plan 04-19** kann die Entscheidungsvorlage schreiben: die beiden Umgebungsvariablen stehen fest (`PII_ANNOTATE_GEMINI_KEY`, `PII_ANNOTATE_OPENAI_KEY`), beide Wege der Schlüsselhaltung laufen ohne Codeänderung, und die Kostenzahl ist gerechnet statt geschätzt.
- **Plan 04-20** kann den echten Lauf fahren, sobald die Schlüssel liegen. Was dort noch dazukommt: der PDF-Leser als `reader`, das Öffnungsregister des Tresors, der Hash des Laufordners als `ci/annotate/runs.sha256` und der erste Beleg für die Antwortform beider APIs.
- **Offen für den Owner:** ob die Nutzungsbedingungen beider Anbieter vor dem ersten Aufruf gelesen und zitiert werden sollen (Punkt 4 oben). Die Zusage in D-04-05 hat bisher keinen Beleg.

## Self-Check: PASSED

Alle sieben angelegten Dateien liegen auf der Platte, alle drei Aufgaben-Commits sind Vorfahren von HEAD
(`77f709e`, `be021d3`, `67423c0`), und die Zahl der Commits dieses Plans ist aus
`git rev-list --count 4d293f3..HEAD` gemessen, nicht erzählt.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-22*

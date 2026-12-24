# Plan 04-20, Task 1: Vorlage für den Owner (Kosten, Dokumentliste, Prüfung, Startweg)

Stand: 24.12.2026. Task 1 ist `checkpoint:human-action` und blockierend: ohne Owner-Freigabe startet kein Lauf, geht kein Dokument hinaus, fließt kein Geld. Diese Vorlage ist gerechnet aus den echten Dokumenten und dem echten Laufskript, nicht aus der 04-08-Schätzung abgeschrieben. Es ging nichts ins Netz, kein Schlüsselwert wurde gelesen oder angezeigt.

## 1. Kostenanzeige dieses Laufs (gerechnet, nicht geschätzt)

**Messweg:** Die 120 Holdout-Dokumente liegen lokal unter `<testset>/holdout-plain/`. Jede Datei wurde vor der Messung per sha256 gegen `ci/corpus/local_manifest.json` geprüft (120/120 gleich); dieselben Hashes hat `seal_holdout.py` beim Versiegeln geprüft, also ist das Gemessene byte-gleich mit dem, was CI aus `holdout.sealed` entsiegelt. Gelesen wurde mit genau den Lesern des Laufs: `office_text()` aus `ci/annotate/ask_models.py` für docx/odt, `text_of()` aus `ci/pdf_text.py` für PDF (der Leser, den Plan 04-20 laut Modulkopf hereinreicht). Stückelung, Prompt und Kostenrechnung sind die Funktionen des Laufskripts selbst (`chunks`, `prompt_for`, `estimate`), damit hier genau das steht, was `ANNOTATE-COST` im Lauf drucken wird.

**Ergebnis (die Zeilen, die der Lauf vor dem ersten Aufruf druckt):**

```
ANNOTATE-COST model=gemini-3.1-pro-preview documents=120 input_tokens=133798 output_tokens=240000 usd=3.15
ANNOTATE-COST model=gpt-6.1-sol documents=120 input_tokens=133798 output_tokens=240000 usd=2.67
ANNOTATE-COST-TOTAL usd=5.82
```

**Rechnung, nachvollziehbar:**

| Posten | Wert | Herkunft |
|---|---|---:|
| Eingabezeichen gesamt (Prompt + Text + 1, je Stück) | 535.008 | gemessen über alle 120 Stücke |
| Dokumenttext gesamt | 381.408 Zeichen | gemessen (min 1.402, Median 2.943, max 5.056 je Dokument) |
| Prompt je Anfrage | 1.278 (de), 1.279 (en), 1.282 (fr) Zeichen | holdout.v1.txt mit eingesetzter Sprache, gemessen |
| Eingabe-Token je Modell | 133.798 | Summe ceil(Zeichen/4) je Stück, Faustzahl chars/4 |
| Ausgabe-Token je Modell | 240.000 | ANNAHME: 2.000 je Dokument (Muster 9), ungemessen |
| Gemini 3.1 Pro Preview | 133.798/1M×2 $ + 240.000/1M×12 $ = 0,2676 + 2,88 = **3,1476 $** | Preise 2/12 $ je 1M, Anbieterseite 22.12.2026 |
| GPT-6.1 Sol | 133.798/1M×2 $ + 240.000/1M×10 $ = 0,2676 + 2,40 = **2,6676 $** | Preise 2/10 $ je 1M, Anbieterseite |
| **Summe je Durchlauf** | **5,8152 $** | |
| **Drei Durchläufe (Rahmen O-04-01: 21,60 $)** | **17,45 $** | 3 × 5,8152 |

**Abweichung zur 7,20-$-Schätzung aus 04-08, ehrlich:** Die Schätzung nahm 16.000 Zeichen je Dokument an (480.000 Eingabe-Token je Modell). Die echten Dokumente sind viel kürzer: im Mittel 4.458 Zeichen je Anfrage einschließlich Prompt, kein Dokument über 5.056 Textzeichen, jedes passt in ein Stück (120 Anfragen je Modell, 240 gesamt). Die Eingabeseite sinkt dadurch von 480.000 auf 133.798 Token, der Durchlauf von 7,20 $ auf 5,82 $, also 1,38 $ darunter. Zwei Unsicherheiten bleiben und können die echten Kosten über die Rechnung heben:

1. chars/4 ist eine Faustzahl; deutsche Texte können je Zeichen mehr Token kosten. Selbst Faktor 2 auf der Eingabe (267.596 Token) höbe den Durchlauf nur auf 6,35 $.
2. Die Ausgabeseite ist eine Annahme, und beide Anbieter zählen Denk-Token zur Ausgabe (04-API-FORM.md). Nach Lauf 1 werden die echten Kosten gegengerechnet; über dem Rahmen wird angehalten (O-04-01).

**Guthaben gegen Bedarf (3 Läufe):** OpenAI 14,18 $ vorhanden, Bedarf ca. 8,00 $. Gemini 15 $ vorhanden, Bedarf ca. 9,44 $. Beide gedeckt, mit Luft auch bei den genannten Unsicherheiten.

## 2. Dokumentliste: was hinausgeht

**Zahl: 120 Dokumente**, alle aus dem Holdout (`part=holdout`), kein einziges aus dem Entwicklungsteil. Verteilung: DE 72, EN 24, FR 24; je 30 docx, odt, pdf_scan, pdf_text. **Alle 120 tragen `public: true` und `personal_data: none`** (im Holdout liegt kein `officials_only`-Dokument). Die vollständige Tabelle je Datei steht in Abschnitt 7.

**Woran das Skript erkennt, dass nur ausdrücklich öffentliche Dokumente hinausgehen** (`ci/annotate/ask_models.py`, belegt mit Zeilen):

- `selected()` (Z. 676 bis 689) nimmt ausschließlich Manifestzeilen mit `part == "holdout"`; eine Datei im Verzeichnis ohne Manifestzeile bricht den ganzen Lauf ab, bevor irgendetwas hinausgeht.
- `gate()` (Z. 289 bis 310) läuft je Datei VOR dem Versand und verlangt: alle sechs Felder vorhanden (ein fehlendes Feld ist ein Abbruch und gilt nie als `none`), `personal_data` in {none, officials_only}, `public` true, und `public` wird nach der Regel aus Plan 04-09 NACHGERECHNET statt geglaubt (`public_by_the_rule()`, Z. 274 bis 287: personenbezugsarm UND (derivative_may_be_published ODER verbatim_share == 0,0)). Zuletzt muss der sha256 der Datei dem Manifestwert gleichen.

**Belegt durch Messung (jede Kontrolle einzeln, Protokolle als Dateien mit echtem Exit-Code):**

- Positivlauf: `gate()` über alle 120 Zeilen, 120/120 ok, Exit 0.
- Negativkontrollen: vier präparierte Zeilen (personal_data "full", public false, falscher sha256, fehlendes Feld verbatim_share), alle vier abgewiesen, 4/4.
- Streuner-Kontrolle, ungeplant und echt: lokal liegt `documents/.claude-active` (Claim-Marker einer Parallel-Session, keine Testsatzdatei), und `selected()` bricht genau deshalb ab ("1 Datei(en) ohne Manifestzeile"). Die Streuner-Prüfung feuert also wirklich. In CI kommt der Satz aus dem entsiegelten Archiv, in dem diese Datei nicht liegt.

## 3. Die Prüfung, die das Skript VOR dem Lauf ausführt

Reihenfolge in `run_once()` (ask_models.py, gelesen), bevor der erste Aufruf hinausgeht:

1. `ci/corpus/local_manifest.json` lesen, Holdout-Zeilen wählen, Streuner-Prüfung über `documents/` (Abbruch bei jeder Datei ohne Manifestzeile).
2. Netzziel-Allowlist: beide Modell-Adressen müssen https auf Port 443 und exakt einer der zwei API-Hosts sein (`generativelanguage.googleapis.com`, `api.openai.com`); Weiterleitungen nur innerhalb der Allowlist, sonst Abbruch.
3. Schlüssel nur aus der Umgebung (`PII_ANNOTATE_GEMINI_KEY`, `PII_ANNOTATE_OPENAI_KEY`); fehlt einer, bricht der Lauf ab und sagt genau das. Kein Schlüssel in Log, Artefakt oder Fehlermeldung.
4. Der Laufordner darf nicht im Repository-Baum liegen (Modellantworten sind kein Datensatz, Muster 9), sonst Abbruch vor jedem Aufruf.
5. Je Datei das Tor aus Abschnitt 2, mit Logzeile `ANNOTATE-GATE path=... result=ok`; erst wenn ALLE 120 durch sind, geht es weiter.
6. Kostenzeilen (`ANNOTATE-COST`, Abschnitt 1) ins Log, VOR dem ersten Aufruf.
7. Während des Laufs: ein Stück über 24.000 Zeichen geht nie hinaus; eine Antwort, die nicht als JSON aufgeht, `finish_reason` ungleich Erfolgswert oder `truncated: true` gilt als Fehlschlag des Laufs, nie als kurzes Ergebnis.

Der `--check`-Modus fährt Schritte 1, 2 und 5 ohne Schlüssel und ohne Netz; er ist der Trockenlauf des Tors.

**D-04-05, store:false, geprüft wie verlangt:** Die Punkte aus 04-TERMS.md/04-API-FORM.md SIND umgesetzt, kein Befund: `"store": false` steht in beiden Anfragekörpern (`body()`, Z. 404 Gemini, Z. 409 OpenAI) und in `request.json`; drei Tests halten das fest (`backend/tests/test_ci_annotate.py`, u. a. Z. 682 und 693: `store is False` je Modell, kein abgekündigtes Feld im Körper). Offen bleiben nur die in 04-API-FORM benannten Vermutungen, die erst der erste echte Aufruf klärt ($schema/title bei OpenAI im strikten Modus, erste Nachricht in `answer_of()`, Schlüsselreihenfolge durch sort_keys).

## 4. Der genaue Startweg, und ein Befund dazu

**Befund (kein stiller Fix, Owner entscheidet):** Es gibt heute KEINEN Workflow, der `ask_models.py` fährt. Der einzige workflow_dispatch der Umgebung release-gate ist `gate.yml`, und der fährt `ci/eval/gate_run.py` (E1-Messreihe), nicht den Fremdmodell-Lauf. Plan 04-20 nennt in files_modified auch keinen Workflow. Task 2 muss den Dispatch-Weg also bauen (Abweichung Regel 3, hier vorab gezeigt). Zwei Wege:

- **Empfehlung: eigener Workflow `annotate.yml`** nach dem Muster von gate.yml: nur `workflow_dispatch` (Eingaben `archive_url`, `reason`), `permissions: contents: read`, ein Job in der Umgebung `release-gate` (Pflichtfreigabe je Lauf), Archiv holen und per `sha256sum -c` gegen `ci/eval/holdout.sha256` wiegen BEVOR irgendetwas öffnet, dann ein einziger Messschritt mit den drei Schlüsseln (PII_HOLDOUT_KEY zum Entsiegeln, beide PII_ANNOTATE_* für die Aufrufe), Laufordner außerhalb des Checkouts, Rohantworten plus SHA256SUMS und die Registerzeile als Artefakt hinaus (der Job kann mit contents: read nichts zurückschreiben); `ci/annotate/runs.sha256` und die Registerzeile kommen danach als sichtbarer Commit in den Baum.
- Alternative: gate.yml um einen Annotate-Schalter erweitern; das vermischt zwei Läufe in einem Workflow und macht die Freigabe unschärfer.

**Zu beachten, sichtbare Regeländerung statt stiller Handgriff:** `backend/tests/test_workflows.py` erlaubt `PII_HOLDOUT_KEY` heute nur in gate.yml, genau eine Secrets-Zeile. Ein annotate.yml, das den Holdout entsiegelt, braucht eine bewusste Fortschreibung dieser Regel samt Selbsttest.

**Zweites Detail für Task 2:** Als Skript gestartet (`python -I ci/annotate/ask_models.py <testsetdir> <runsdir>`) nutzt ask_models `document_text()`, das `.pdf` absichtlich abweist; der Modulkopf sagt "Plan 04-20 reicht ihn als reader herein". Task 2 braucht also einen kleinen Runner, der `main()` mit dem PDF-Leser (`ci/pdf_text.py`, `text_of()`) aufruft; genau mit diesem Leser ist die Kostenanzeige oben gerechnet. Jede Öffnung des Tresors hängt eine Registerzeile an `.planning/holdout-openings.jsonl` an (heute 1 Zeile, die Probeöffnung).

## 5. Was fehlt, und warum der Lauf ohne es nicht starten kann

1. **`PII_HOLDOUT_KEY` liegt NICHT in der Umgebung release-gate** (Stand 04-23, unverändert). Der Holdout-Klartext existiert im Runner nur durch Entsiegeln von `holdout.sealed` (AESGCM); ohne den Schlüssel öffnet nichts, und es gibt keinen anderen Weg zu den Dokumenten in CI. Beleg am echten Runner: Trockenlauf 51487698960, Hash-Schritt grün (`fetched.sealed: OK` gegen die Festlegung ea207833...), dann Exit 2 mit `GATE-REFUSED reason=KeyNotAvailable`, 0 Artefakte, Register 1 vorher = 1 nachher. Der Owner legt den Wert aus `C:\Users\Student\pii-holdout-key\release-gate.holdoutkey` selbst ab (eine Zeile, 64 Hex-Zeichen); kein Agent liest oder zeigt ihn.
2. **Der Annotate-Dispatch existiert noch nicht** (Befund Abschnitt 4); Task 2 baut ihn nach Owner-Entscheid.

**Vorhanden und belegt:** PII_ANNOTATE_GEMINI_KEY und PII_ANNOTATE_OPENAI_KEY tragen Werte in der Umgebung (04-19); Guthaben geladen (OpenAI 14,18 $, Gemini 15 $, Owner 24.12.); das Archiv liegt öffentlich als Release-Asset `holdout-seal-1/holdout.sealed` (14.745.628 Byte, sha256 = Festlegung); das zweite Push-Tor ist belegt (04-23, a13607f, alle 6 Workflows grün).

## 6. Owner-Handgriffe und Freigabe (resume-signal des Plans)

1. `PII_HOLDOUT_KEY` als drittes Geheimnis der Umgebung release-gate ablegen.
2. Kostenanzeige (5,82 $ je Durchlauf, 17,45 $ für drei, Rahmen 21,60 $) und Dokumentzahl (120, alle public true, alle personal_data none) prüfen.
3. Entscheid zum Startweg: eigener `annotate.yml` (Empfehlung) oder Erweiterung von gate.yml, samt bewusster Fortschreibung der Schlüsselregel in test_workflows.py.
4. Dann: "Schluessel liegen, Lauf freigegeben" (plus Entscheid aus 3), oder Einwände.

**Beleg-Dateien dieses Task-1-Laufs** (lokal im Worktree, gitignoriert unter `ci/eval/out/task1/`, nie im Repo): `kosten_task1.py` (Messskript), `kosten_task1.json` (vollständiges Ergebnis mit allen Kontrollen), `kosten_task1.log` (Exit 0), `tabelle.py`, `zusammenfassung.py`. Kein Dokumentinhalt und kein Goldwert in irgendeiner Ausgabe.

## 7. Die 120 Dokumente, je Datei public und personal_data

Zeichen je Format (gemessen): docx 77.771, odt 143.435, pdf_scan 109.831, pdf_text 50.371. Jedes Dokument passt in ein Stück (kein Dokument über 24.000 Zeichen), also 120 Anfragen je Modell.

| Nr | doc_id | Format | Sprache | public | personal_data | Textzeichen | Stücke |
|---:|--------|--------|---------|--------|---------------|------------:|-------:|
| 1 | de-hol-docx-bescheid-01 | docx | de | True | none | 2729 | 1 |
| 2 | de-hol-docx-bescheid-08 | docx | de | True | none | 2767 | 1 |
| 3 | de-hol-docx-bescheid-15 | docx | de | True | none | 2754 | 1 |
| 4 | de-hol-docx-buergerbrief-07 | docx | de | True | none | 2715 | 1 |
| 5 | de-hol-docx-buergerbrief-14 | docx | de | True | none | 2750 | 1 |
| 6 | de-hol-docx-ifg_antwort-02 | docx | de | True | none | 2810 | 1 |
| 7 | de-hol-docx-ifg_antwort-09 | docx | de | True | none | 2778 | 1 |
| 8 | de-hol-docx-ifg_antwort-16 | docx | de | True | none | 2786 | 1 |
| 9 | de-hol-docx-protokoll-05 | docx | de | True | none | 2311 | 1 |
| 10 | de-hol-docx-protokoll-12 | docx | de | True | none | 2794 | 1 |
| 11 | de-hol-docx-ratsvorlage-04 | docx | de | True | none | 2275 | 1 |
| 12 | de-hol-docx-ratsvorlage-11 | docx | de | True | none | 2323 | 1 |
| 13 | de-hol-docx-ratsvorlage-18 | docx | de | True | none | 2297 | 1 |
| 14 | de-hol-docx-urteil-03 | docx | de | True | none | 2752 | 1 |
| 15 | de-hol-docx-urteil-10 | docx | de | True | none | 2538 | 1 |
| 16 | de-hol-docx-urteil-17 | docx | de | True | none | 2772 | 1 |
| 17 | de-hol-docx-vermerk-06 | docx | de | True | none | 2757 | 1 |
| 18 | de-hol-docx-vermerk-13 | docx | de | True | none | 2751 | 1 |
| 19 | de-hol-odt-bescheid-01 | odt | de | True | none | 4968 | 1 |
| 20 | de-hol-odt-bescheid-08 | odt | de | True | none | 4940 | 1 |
| 21 | de-hol-odt-bescheid-15 | odt | de | True | none | 4941 | 1 |
| 22 | de-hol-odt-buergerbrief-07 | odt | de | True | none | 4886 | 1 |
| 23 | de-hol-odt-buergerbrief-14 | odt | de | True | none | 4918 | 1 |
| 24 | de-hol-odt-ifg_antwort-02 | odt | de | True | none | 4940 | 1 |
| 25 | de-hol-odt-ifg_antwort-09 | odt | de | True | none | 4936 | 1 |
| 26 | de-hol-odt-ifg_antwort-16 | odt | de | True | none | 4912 | 1 |
| 27 | de-hol-odt-protokoll-05 | odt | de | True | none | 4498 | 1 |
| 28 | de-hol-odt-protokoll-12 | odt | de | True | none | 4928 | 1 |
| 29 | de-hol-odt-ratsvorlage-04 | odt | de | True | none | 4513 | 1 |
| 30 | de-hol-odt-ratsvorlage-11 | odt | de | True | none | 4501 | 1 |
| 31 | de-hol-odt-ratsvorlage-18 | odt | de | True | none | 4500 | 1 |
| 32 | de-hol-odt-urteil-03 | odt | de | True | none | 4951 | 1 |
| 33 | de-hol-odt-urteil-10 | odt | de | True | none | 4767 | 1 |
| 34 | de-hol-odt-urteil-17 | odt | de | True | none | 4949 | 1 |
| 35 | de-hol-odt-vermerk-06 | odt | de | True | none | 4909 | 1 |
| 36 | de-hol-odt-vermerk-13 | odt | de | True | none | 4899 | 1 |
| 37 | de-hol-pdf_scan-bescheid-01 | pdf_scan | de | True | none | 3952 | 1 |
| 38 | de-hol-pdf_scan-bescheid-08 | pdf_scan | de | True | none | 3928 | 1 |
| 39 | de-hol-pdf_scan-bescheid-15 | pdf_scan | de | True | none | 3991 | 1 |
| 40 | de-hol-pdf_scan-buergerbrief-07 | pdf_scan | de | True | none | 4061 | 1 |
| 41 | de-hol-pdf_scan-buergerbrief-14 | pdf_scan | de | True | none | 3951 | 1 |
| 42 | de-hol-pdf_scan-ifg_antwort-02 | pdf_scan | de | True | none | 3966 | 1 |
| 43 | de-hol-pdf_scan-ifg_antwort-09 | pdf_scan | de | True | none | 3966 | 1 |
| 44 | de-hol-pdf_scan-ifg_antwort-16 | pdf_scan | de | True | none | 3964 | 1 |
| 45 | de-hol-pdf_scan-protokoll-05 | pdf_scan | de | True | none | 3033 | 1 |
| 46 | de-hol-pdf_scan-protokoll-12 | pdf_scan | de | True | none | 4060 | 1 |
| 47 | de-hol-pdf_scan-ratsvorlage-04 | pdf_scan | de | True | none | 2983 | 1 |
| 48 | de-hol-pdf_scan-ratsvorlage-11 | pdf_scan | de | True | none | 2943 | 1 |
| 49 | de-hol-pdf_scan-ratsvorlage-18 | pdf_scan | de | True | none | 2995 | 1 |
| 50 | de-hol-pdf_scan-urteil-03 | pdf_scan | de | True | none | 4059 | 1 |
| 51 | de-hol-pdf_scan-urteil-10 | pdf_scan | de | True | none | 3634 | 1 |
| 52 | de-hol-pdf_scan-urteil-17 | pdf_scan | de | True | none | 3878 | 1 |
| 53 | de-hol-pdf_scan-vermerk-06 | pdf_scan | de | True | none | 4046 | 1 |
| 54 | de-hol-pdf_scan-vermerk-13 | pdf_scan | de | True | none | 4028 | 1 |
| 55 | de-hol-pdf_text-bescheid-01 | pdf_text | de | True | none | 1809 | 1 |
| 56 | de-hol-pdf_text-bescheid-08 | pdf_text | de | True | none | 1832 | 1 |
| 57 | de-hol-pdf_text-bescheid-15 | pdf_text | de | True | none | 1816 | 1 |
| 58 | de-hol-pdf_text-buergerbrief-07 | pdf_text | de | True | none | 1776 | 1 |
| 59 | de-hol-pdf_text-buergerbrief-14 | pdf_text | de | True | none | 1766 | 1 |
| 60 | de-hol-pdf_text-ifg_antwort-02 | pdf_text | de | True | none | 1831 | 1 |
| 61 | de-hol-pdf_text-ifg_antwort-09 | pdf_text | de | True | none | 1802 | 1 |
| 62 | de-hol-pdf_text-ifg_antwort-16 | pdf_text | de | True | none | 1824 | 1 |
| 63 | de-hol-pdf_text-protokoll-05 | pdf_text | de | True | none | 1402 | 1 |
| 64 | de-hol-pdf_text-protokoll-12 | pdf_text | de | True | none | 1823 | 1 |
| 65 | de-hol-pdf_text-ratsvorlage-04 | pdf_text | de | True | none | 1412 | 1 |
| 66 | de-hol-pdf_text-ratsvorlage-11 | pdf_text | de | True | none | 1457 | 1 |
| 67 | de-hol-pdf_text-ratsvorlage-18 | pdf_text | de | True | none | 1438 | 1 |
| 68 | de-hol-pdf_text-urteil-03 | pdf_text | de | True | none | 1838 | 1 |
| 69 | de-hol-pdf_text-urteil-10 | pdf_text | de | True | none | 1645 | 1 |
| 70 | de-hol-pdf_text-urteil-17 | pdf_text | de | True | none | 1822 | 1 |
| 71 | de-hol-pdf_text-vermerk-06 | pdf_text | de | True | none | 1785 | 1 |
| 72 | de-hol-pdf_text-vermerk-13 | pdf_text | de | True | none | 1795 | 1 |
| 73 | en-hol-docx-bescheid-01 | docx | en | True | none | 2702 | 1 |
| 74 | en-hol-docx-ifg_antwort-02 | docx | en | True | none | 2737 | 1 |
| 75 | en-hol-docx-protokoll-05 | docx | en | True | none | 2771 | 1 |
| 76 | en-hol-docx-ratsvorlage-04 | docx | en | True | none | 2289 | 1 |
| 77 | en-hol-docx-urteil-03 | docx | en | True | none | 2293 | 1 |
| 78 | en-hol-docx-vermerk-06 | docx | en | True | none | 2320 | 1 |
| 79 | en-hol-odt-bescheid-01 | odt | en | True | none | 4924 | 1 |
| 80 | en-hol-odt-ifg_antwort-02 | odt | en | True | none | 4912 | 1 |
| 81 | en-hol-odt-protokoll-05 | odt | en | True | none | 4918 | 1 |
| 82 | en-hol-odt-ratsvorlage-04 | odt | en | True | none | 4539 | 1 |
| 83 | en-hol-odt-urteil-03 | odt | en | True | none | 4525 | 1 |
| 84 | en-hol-odt-vermerk-06 | odt | en | True | none | 4528 | 1 |
| 85 | en-hol-pdf_scan-bescheid-01 | pdf_scan | en | True | none | 3981 | 1 |
| 86 | en-hol-pdf_scan-ifg_antwort-02 | pdf_scan | en | True | none | 3998 | 1 |
| 87 | en-hol-pdf_scan-protokoll-05 | pdf_scan | en | True | none | 4019 | 1 |
| 88 | en-hol-pdf_scan-ratsvorlage-04 | pdf_scan | en | True | none | 3086 | 1 |
| 89 | en-hol-pdf_scan-urteil-03 | pdf_scan | en | True | none | 3044 | 1 |
| 90 | en-hol-pdf_scan-vermerk-06 | pdf_scan | en | True | none | 3039 | 1 |
| 91 | en-hol-pdf_text-bescheid-01 | pdf_text | en | True | none | 1809 | 1 |
| 92 | en-hol-pdf_text-ifg_antwort-02 | pdf_text | en | True | none | 1783 | 1 |
| 93 | en-hol-pdf_text-protokoll-05 | pdf_text | en | True | none | 1796 | 1 |
| 94 | en-hol-pdf_text-ratsvorlage-04 | pdf_text | en | True | none | 1421 | 1 |
| 95 | en-hol-pdf_text-urteil-03 | pdf_text | en | True | none | 1447 | 1 |
| 96 | en-hol-pdf_text-vermerk-06 | pdf_text | en | True | none | 1428 | 1 |
| 97 | fr-hol-docx-bescheid-01 | docx | fr | True | none | 2478 | 1 |
| 98 | fr-hol-docx-ifg_antwort-02 | docx | fr | True | none | 2384 | 1 |
| 99 | fr-hol-docx-protokoll-05 | docx | fr | True | none | 2935 | 1 |
| 100 | fr-hol-docx-ratsvorlage-04 | docx | fr | True | none | 2470 | 1 |
| 101 | fr-hol-docx-urteil-03 | docx | fr | True | none | 2349 | 1 |
| 102 | fr-hol-docx-vermerk-06 | docx | fr | True | none | 2384 | 1 |
| 103 | fr-hol-odt-bescheid-01 | odt | fr | True | none | 4658 | 1 |
| 104 | fr-hol-odt-ifg_antwort-02 | odt | fr | True | none | 4649 | 1 |
| 105 | fr-hol-odt-protokoll-05 | odt | fr | True | none | 5056 | 1 |
| 106 | fr-hol-odt-ratsvorlage-04 | odt | fr | True | none | 4600 | 1 |
| 107 | fr-hol-odt-urteil-03 | odt | fr | True | none | 4648 | 1 |
| 108 | fr-hol-odt-vermerk-06 | odt | fr | True | none | 4622 | 1 |
| 109 | fr-hol-pdf_scan-bescheid-01 | pdf_scan | fr | True | none | 3434 | 1 |
| 110 | fr-hol-pdf_scan-ifg_antwort-02 | pdf_scan | fr | True | none | 3453 | 1 |
| 111 | fr-hol-pdf_scan-protokoll-05 | pdf_scan | fr | True | none | 4341 | 1 |
| 112 | fr-hol-pdf_scan-ratsvorlage-04 | pdf_scan | fr | True | none | 3333 | 1 |
| 113 | fr-hol-pdf_scan-urteil-03 | pdf_scan | fr | True | none | 3388 | 1 |
| 114 | fr-hol-pdf_scan-vermerk-06 | pdf_scan | fr | True | none | 3277 | 1 |
| 115 | fr-hol-pdf_text-bescheid-01 | pdf_text | fr | True | none | 1588 | 1 |
| 116 | fr-hol-pdf_text-ifg_antwort-02 | pdf_text | fr | True | none | 1569 | 1 |
| 117 | fr-hol-pdf_text-protokoll-05 | pdf_text | fr | True | none | 1992 | 1 |
| 118 | fr-hol-pdf_text-ratsvorlage-04 | pdf_text | fr | True | none | 1502 | 1 |
| 119 | fr-hol-pdf_text-urteil-03 | pdf_text | fr | True | none | 1559 | 1 |
| 120 | fr-hol-pdf_text-vermerk-06 | pdf_text | fr | True | none | 1604 | 1 |

## Owner-Entscheid zu Task 1 (nachgetragen von der Hauptsitzung)

Am 24.12.2026 (~03:15 UTC) hat der Owner die Vorlage freigegeben, woertlich: **"Und freigegeben"** (auf die Vorlage mit 5,82 $/Durchlauf, drei Durchlaeufe 17,45 $, 120 Dokumente alle public/none, Empfehlung eigener annotate.yml). Startweg damit: **eigener Workflow annotate.yml** nach gate.yml-Muster (Empfehlung von Agent und Hauptsitzung, von der Freigabe umfasst).

Auflage des Owners aus derselben Unterhaltung, woertlich: **"Ich möchte dass der Test möglichst mit echten oder realistischen Daten gemacht wird damit es nachher aussagekräftig ist"**. Einordnung der Hauptsitzung (dem Owner so berichtet): Die Struktur von 204/240 Testsatz-Dokumenten stammt aus 17 echten deutschen Behoerdenquellen, die Dateien entstehen ueber echte Strecken (LibreOffice, Tesseract-OCR), die Personendaten sind bewusst Kunstwerte mit echten Pruefziffern, weil diese Dokumente zu OpenAI und Google gehen und echte Buergerdaten dort selbst das Leck waeren. Die aussagekraeftige Messung auf ECHTEN Behoerdenunterlagen bleibt die lokale (Regel vom 28.11.2026, Leckrate 0, verlaesst nie den Rechner). Diese Auflage ist bei der Auswertung (Task 3) und im Phasenabschluss (04-21) ausdruecklich mitzufuehren.

PII_HOLDOUT_KEY lag zum Zeitpunkt der Freigabe bereits in der Umgebung release-gate (3 Secrets, von der Hauptsitzung ueber Namen verifiziert).

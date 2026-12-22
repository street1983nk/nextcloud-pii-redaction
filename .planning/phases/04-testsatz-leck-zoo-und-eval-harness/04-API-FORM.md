# Phase 4: Anfrage- und Antwortform der zwei Fremdmodell-Schnittstellen gegen die Anbieterdoku

Stand: 22.12.2026. Anlass: 04-17-SUMMARY Punkte 1 bis 3 halten fest, dass `body()` und `answer_of()` in `ci/annotate/ask_models.py` nie gegen die Unterlagen der Anbieter geprüft wurden. Hier steht diese Prüfung. Gelesen wurde nur Dokumentation, es ging kein Aufruf an ein Modell hinaus und es gibt weiterhin keinen Schlüssel. "Belegt" heißt deshalb: steht so in der Doku vom 22.12.2026. Ob die Schnittstelle sich so verhält, zeigt erst der erste echte Aufruf in Plan 04-20.

Am Code ist nichts geändert. Die Änderungen unten berühren den festgeschriebenen Anfragekörper und sind ein Owner-Entscheid (Vorlage in Plan 04-19).

## Ergebnis in einem Satz

So, wie `body()` heute steht, wäre der erste echte Aufruf bei OpenAI nach der Doku abgewiesen worden (nicht unterstützter Parameter `temperature`), und bei Gemini benutzt er ein abgekündigtes Schemafeld, das zwei unserer Schemaschlüssel nicht kennt.

## Gemini, `generateContent` auf v1beta, Modell `gemini-3.1-pro-preview`

| Punkt | Urteil | Beleg |
|-------|--------|-------|
| Modell und Endpunkt verfügbar | stimmt | Deprecations, Zeile des Modells: "No shutdown date announced". `llms.txt`: "`generateContent` is still supported for existing integrations, but is considered a legacy API." |
| `generationConfig.responseSchema` mit `schema.json` | **stimmt nicht** | API-Beschreibung v1beta (Revision 20261221) zum Feld: "Deprecated. Use `response_format` instead." Der Typ `Schema` kennt weder `$schema` noch `additionalProperties`. Heutiger Weg im REST-Körper: `"responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": {...}}}`, dort wird `additionalProperties` unterstützt. |
| `candidateCount: 1` | **stimmt nicht** | Troubleshooting: "Candidate count: 1-8 (integer, unsupported on Gemini 3 and 4)". |
| `temperature: 0` | erlaubt, aber ausdrücklich abgeraten | Zu Gemini 3: "we strongly recommend not changing the default values" und "Remove these parameters from all requests." |
| Feld `model` im Körper | erlaubt, Wertform weicht ab | Referenz: Format `models/{model}`; der Code schickt den nackten Namen. Die REST-Beispiele lassen das Feld im Körper weg, der Pfad trägt es. |
| Antwortform | stimmt | `finishReason` gleich `STOP`, Text in `content.parts[].text`. Gedankenteile kommen nur mit `includeThoughts`, das der Körper nicht setzt. Neuer Wert `CONTINUATION` (unfertig an der Tokengrenze) fällt im Leser richtig als Fehlschlag. |
| Speicherung | **neu, betrifft D-04-05** | "Starting October 26, 2026, the Generate Content API stores requests by default for *new* projects." Aufbewahrung der Protokolle 55 Tage. "The request-level `store` property takes precedence over the project-level setting." Das Projekt für diesen Lauf wird neu sein. |
| Preis | stimmt, jetzt belegt | Preisseite: Eingabe "$2.00, prompts <= 200k tokens", Ausgabe "$12.00" einschließlich Denk-Token. Im Free Tier "Not available". |

## OpenAI, `POST /v1/responses`, Modell `gpt-6.1-sol`

| Punkt | Urteil | Beleg |
|-------|--------|-------|
| Modell und Preis | stimmt | Modellseite: "Model ID: `gpt-6.1-sol`", Eingabe 2 $, Ausgabe 10 $ je Million Token. |
| Form von `input` und `text.format` | stimmt | `input_text` in einer Nachricht mit `role`, `text.format` mit `type: "json_schema"`, `name`, `strict`, `schema`. |
| `temperature: 0` | **stimmt nicht** | Leitfaden zum Modell: "GPT-6 Astra and GPT-6.1 Sol do not support the `none` reasoning effort" und "When reasoning effort is not `none`, remove `temperature`, `top_p`, and `top_logprobs`." |
| `schema.json` im strikten Modus | erfüllt, mit einer Lücke | `additionalProperties: false` in beiden Objekten, alle Felder in `required`. Ob `$schema`, `title` und die `description` an der Wurzel durchgehen, sagt die Doku nicht; nur: "call the API with an unsupported JSON Schema, you will receive an error." |
| `store` nicht gesetzt | **betrifft D-04-05** | Referenz: "Defaults to true when omitted. If set to true, response data will be stored for at least 30 days". Siehe 04-TERMS.md Abschnitt 2. |
| Antwortform | stimmt, erste Nachricht nicht zugesichert | `status` gleich `completed`, `incomplete_details` leer. Aber: "It is not safe to assume that the model's text output is present at `output[0].content[0].text`." `output` kann vor der Nachricht andere Elemente tragen, eine Nachricht kann eine Ablehnung statt Text enthalten. |

## Änderungen an `ci/annotate/ask_models.py`, durch Doku belegt

1. Gemini: `responseMimeType` und `responseSchema` ersetzen durch `responseFormat.text` mit `mimeType` und `schema`.
2. Gemini: `candidateCount` streichen.
3. Beide: `temperature` streichen, auch aus `request.json` und den Docstrings. Folge für das Konzept: Die Wiederholbarkeit hing nie an `temperature`, sie kommt nach dem Modulkopf aus dem eingefrorenen Artefakt.
4. Beide: `"store": false` setzen (Owner-Punkt 1 aus 04-TERMS.md, jetzt für beide Anbieter).
5. Gemini: `model` im Körper weglassen oder als `models/gemini-3.1-pro-preview` schreiben.
6. Kommentar an `MODELS`: Der Gemini-Preis ist aus der Anbieterseite belegt. Die Ausgabe zählt Denk-Token mit, `OUTPUT_TOKENS_PER_DOCUMENT = 2000` unterschätzt die Kosten deshalb bei beiden Modellen.

## Vermutungen, die erst der erste echte Aufruf klärt

- Ob OpenAI im strikten Modus `$schema`, `title` und die Wurzel-`description` annimmt. Sicherer ist, sie vor dem Versand abzustreifen.
- `answer_of()` nimmt die erste `message`. Robuster wäre: bei mehr als einer Nachricht abbrechen und einen `refusal`-Teil ausdrücklich als Fehlschlag melden (heute würde er als leerer Text an `json.loads` scheitern).
- `body_bytes()` sortiert mit `sort_keys=True` auch die Schlüssel des Schemas. Beide Anbieter geben die Felder in Schemareihenfolge aus, also `category`, `left_context`, `text` statt `text` zuerst. Die Wirkung auf die Güte ist unbekannt.
- Ob Gemini die klein geschriebenen Typnamen des Schemas über `responseFormat` annimmt, sagt keine Seite.

## Quellen, alle abgerufen am 22.12.2026

- https://aistudio.google.com/docs/deprecations
- https://aistudio.google.com/api-reference/generate-content/generate-content
- https://generativelanguage.googleapis.com/$discovery/rest?version=v1beta (schlüssellose API-Beschreibung, Revision 20261221)
- https://aistudio.google.com/docs/structured-output
- https://aistudio.google.com/docs/troubleshooting
- https://aistudio.google.com/docs/whats-new-gemini-3.5
- https://aistudio.google.com/docs/logs-datasets
- https://aistudio.google.com/docs/pricing
- https://aistudio.google.com/llms.txt
- https://developers.openai.com/api/docs/models/gpt-6.1-sol
- https://developers.openai.com/api/docs/guides/latest-model/gpt-6-astra
- https://developers.openai.com/api/docs/guides/structured-outputs
- https://developers.openai.com/api/docs/guides/text
- https://developers.openai.com/api/reference/resources/responses/methods/create

## Nachtrag vom selben Tag: umgesetzt nach Owner-Freigabe

Der Owner hat die sechs belegten Änderungen am 22.12.2026 freigegeben ("wie du empfiehlst, aber genau prüfen und nicht vermuten"). Vor der Umsetzung ist jeder Punkt in den abgelegten Doku-Texten noch einmal selbst nachgelesen worden, nicht aus dem Bericht übernommen. Dabei haben sich zwei Dinge geschärft:

- **Feld `model` bei Gemini: weggelassen.** Die API-Beschreibung führt `model` als Pfadparameter mit dem Muster `^models/[^/]+$`, und das REST-Beispiel des Anbieters zu strukturierten Ausgaben trägt es im Körper nicht. Ob ein zweites Mal im Körper angenommen würde, sagt keine Seite, also steht es dort nicht mehr. Der Laufordner nennt das Modell weiterhin in `request.json` und je Anfrage.
- **Klein geschriebene Typnamen: belegt.** Dasselbe REST-Beispiel schreibt `"type": "object"` und `"type": "string"` unter `responseFormat.text.schema`. Dieser Punkt ist damit keine Vermutung mehr.

Stand im Code (`ci/annotate/ask_models.py`): kein Stichprobenparameter in beiden Körpern, Gemini über `responseFormat.text` mit `mimeType` `APPLICATION_JSON`, kein `candidateCount`, `"store": false` in beiden Körpern und in `request.json`, Preis- und Kostenkommentar nachgezogen. `OUTPUT_TOKENS_PER_DOCUMENT` ist bewusst unverändert: Die Zahl ist eine Annahme, und eine andere Zahl wäre nur eine andere Annahme.

Drei neue Tests in `backend/tests/test_ci_annotate.py` halten das fest: kein vom Anbieter abgelehntes oder abgekündigtes Feld in irgendeiner Tiefe des Körpers, `store` steht ausdrücklich auf `false`, und das Laufprotokoll nennt die Speichereinstellung. Erst rot gesehen (fünf Fehlschläge), dann grün. Vollsuite 4163 passed, 115 skipped, 0 failed.

Unverändert offen bleiben die übrigen Vermutungen oben (`$schema` und `title` bei OpenAI im strikten Modus, erste Nachricht in `answer_of()`, Schlüsselreihenfolge durch `sort_keys`). Sie brauchen den ersten echten Aufruf.

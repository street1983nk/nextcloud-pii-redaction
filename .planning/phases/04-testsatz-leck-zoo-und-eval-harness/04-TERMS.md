# Phase 4: Nutzungsbedingungen der zwei Fremdmodell-Anbieter (Beleg zu D-04-05)

Stand: 22.12.2026. Anlass: D-04-05 nennt "geprüfte Nutzungsbedingungen beider Anbieter", und 04-17-SUMMARY Punkt 4 hält fest, dass dafür in der Phase kein Beleg lag. Dieses Dokument ist der Beleg: Jede Seite wurde am 22.12.2026 abgerufen und gelesen, die Zitate sind wörtlich und englisch, das Fassungsdatum stammt von der Seite selbst. Es ist eine Lesehilfe für den Owner-Entscheid in Plan 04-19 und keine Rechtsberatung. Wo unten "Lesart" steht, ist es eine Deutung dieser Sitzung und kein Wortlaut.

Zur Zitierweise: Typografische Anführungszeichen und Apostrophe der Seiten stehen hier als gerade Zeichen, innere Anführungszeichen als einfache, Auslassungen als [...]. Sonst ist kein Wort geändert.

Der Satz im Modulkopf von `ci/annotate/merge.py` ("in Plan 04-17 nicht gelesen") bleibt wahr und unverändert: gelesen wurde erst hier, nach 04-17.

## Gelesene Dokumente

| Nr | Dokument | Fassung laut Seite | Adresse |
|----|----------|--------------------|---------|
| G1 | Gemini API Additional Terms of Service | Effective March 23, 2026 | https://ai.google.dev/gemini-api/terms |
| G2 | Gemini Developer API pricing | ohne Datum | https://ai.google.dev/gemini-api/docs/pricing |
| G3 | Google APIs Terms of Service | Last modified: November 9, 2021 | https://developers.google.com/terms |
| G4 | Generative AI Prohibited Use Policy | Last Modified: December 17, 2024, Neufassung zum 5. Januar 2027 angekündigt | https://policies.google.com/terms/generative-ai/use-policy |
| G5 | Gemini API, Available regions | ohne Datum | https://ai.google.dev/gemini-api/docs/available-regions |
| O1 | OpenAI Services Agreement | Effective: January 1, 2026 | https://openai.com/policies/services-agreement/ |
| O2 | Data controls in the OpenAI platform | ohne Datum | https://developers.openai.com/api/docs/guides/your-data |
| O3 | OpenAI Usage Policies | Effective: December 17, 2026 | https://openai.com/policies/usage-policies/ |
| O4 | OpenAI Sharing & publication policy | Updated: November 14, 2022 | https://openai.com/policies/sharing-publication-policy/ |
| O5 | OpenAI Service terms | Updated: December 14, 2026 | https://openai.com/policies/service-terms/ |

## 1. Dürfen die Auszeichnungen als Gegenprobe einer Messung dienen?

**OpenAI, ausdrücklich ja.** O3: "You may use OpenAI models for research, software development, model evaluation and benchmarking, and product development, within these boundaries." O1 4.1: "Customer: (a) retains all ownership rights in Input; and (b) owns all Output."

**Google, kein Verbot gefunden.** G1: "Some of our Services allow you to generate original content. Google won't claim ownership over that content." G3 und G4 schweigen zu Evaluation und Benchmark.

**Die Grenze ist bei beiden das Training, und sie trifft genau unsere Hausregel.**

- O1 3.3 (e): Customer will not "except for a Permitted Exception, use Output to develop artificial intelligence models that compete with OpenAI's products and services".
- O1, Permitted Exception: "develop artificial intelligence models primarily intended to categorize, classify, or organize data (e.g., embeddings or classifiers), if these models are not distributed or made commercially available to third parties".
- O3: "You must not use OpenAI models or their outputs to generate, prepare, select, or supply training material or signals for models that are intended as alternatives to or substitutes for OpenAI models or services." Darunter ausdrücklich: "Providing feedback used in training, including labels, scores, rankings, preferences, rewards, or corrections." und "Selecting, filtering, or validating training data, tasks, or trajectories." Und: "They also apply when outputs from product use or evaluation are later used or supplied for those training purposes."
- G1: "You may not use the Services to develop models that compete with the Services (e.g., Gemini API or Google AI Studio)."

Lesart: Die Regel aus D-04-05 und dem Modulkopf von `merge.py` ("ausschließlich der Messung, nie als Trainingsdaten") ist damit keine bloße Vorsicht, sondern die Bedingung, unter der die Nutzung sauber bleibt. Die Ausnahme für Klassifizierer aus O1 hilft uns nicht, weil dieses Produkt an Dritte verteilt wird. Der vorletzte Satz aus O3 heißt praktisch: Auch ein späteres Umwidmen der Auszeichnungen oder eines mit ihrer Hilfe korrigierten Goldstandards zu Trainingsmaterial wäre erfasst. Der Holdout und sein Gold bleiben also dauerhaft Messmaterial.

## 2. Was geschieht mit den Dokumenten, die hinausgehen?

**Google.** Das festgelegte Modell `gemini-3.1-pro-preview` gibt es nur im bezahlten Kontingent: G2 nennt für Eingabe und Ausgabe im Free Tier "Not available" und in der Zeile "Used to improve our products" den Wert "No". Für das bezahlte Kontingent sagt G1: "Google doesn't use your prompts (including associated system instructions, cached content, and files such as images, videos, or documents) or responses to improve our products, and will process your prompts and responses in accordance with the Data Processing Addendum for Products Where Google is a Data Processor." Und: "Google logs prompts and responses for a limited period of time, solely for detecting and preventing violations of the Prohibited Use Policy". Und: "This data may be stored transiently or cached in any country in which Google or its agents maintain facilities." Eine Tageszahl für die Protokollfrist nennt G1 nicht.

**Nachtrag vom selben Tag, betrifft den Code wie bei OpenAI:** Die Protokollseite der Gemini API (https://aistudio.google.com/docs/logs-datasets) sagt: "Starting October 26, 2026, the Generate Content API stores requests by default for *new* projects." Die Protokolle verfallen nach 55 Tagen, und: "The request-level `store` property takes precedence over the project-level setting." Das Projekt für diesen Lauf wird neu sein, also braucht auch der Gemini-Körper `"store": false`. Einzelheiten in 04-API-FORM.md.

Zusatz für den Europäischen Wirtschaftsraum, G1: "If you're in the European Economic Area, Switzerland, or the United Kingdom, the terms under 'How Google uses Your Data' in 'Paid Services' apply to all Services, including Google AI Studio and unpaid quota in the Gemini API, even though they are offered free of charge."

**OpenAI.** O1 4.2: "OpenAI will only use Customer Content as necessary to provide Customer with the Services, comply with applicable law, enforce the OpenAI Policies, and prevent abuse. OpenAI will not use Customer Content to develop or improve the Services, unless Customer explicitly agrees to such use." O2: "By default, abuse monitoring logs are generated for all API feature usage and retained for up to 30 days, unless longer retention is required by law". O1 11.3: nach Vertragsende löscht OpenAI "all Customer Content from its systems within thirty days".

**BEFUND, betrifft den Code:** O2 zur Responses API: "the Responses API has a 30 day Application State retention period by default, or when the `store` parameter is set to `true`. In those cases, response data will be stored for at least 30 days." Der Anfragekörper in `ci/annotate/ask_models.py` (`body()`) setzt `store` nicht. Ohne Änderung läge jede Antwort also zusätzlich zu den Missbrauchsprotokollen mindestens 30 Tage als Anwendungszustand bei OpenAI. `"store": false` schaltet das ab; die Missbrauchsprotokolle bis 30 Tage bleiben davon unberührt und lassen sich nur mit einer von OpenAI genehmigten Zero Data Retention abschalten. Das ist eine Änderung am festgeschriebenen Anfragekörper und gehört deshalb in die Vorlage von 04-19, nicht in einen stillen Handgriff.

## 3. Veröffentlichen und Aufheben

Der Laufordner liegt nach `ask_models.py` nie im Repository, Plan 04-20 hält nur seinen Hash fest. Damit wird keine Rohantwort veröffentlicht. Was bleibt:

- G3 5e, über von den APIs gelieferte Inhalte: "Unless expressly permitted by the content owner or by applicable law, you will not [...] Scrape, build databases, or otherwise create permanent copies of such content, or keep cached copies longer than permitted by the cache header". Vorrangregel in G3: "If there is a conflict between these terms and additional terms applicable to a given API, the additional terms will control for that conflict." Lesart: Für erzeugte Inhalte erhebt Google nach G1 keinen Eigentumsanspruch, die dauerhafte lokale Kopie der Antworten ist deshalb nach unserem Verständnis nicht das, was 5e meint. Das ist eine Deutung und der eine Punkt, an dem der Wortlaut nicht eindeutig ist.
- G3 6c: "You will not make any statement regarding your use of an API which suggests partnership with, sponsorship by, or endorsement by Google without Google's prior written approval." Ein Messbericht darf die Modelle also nennen, aber keine Nähe zu Google andeuten.
- G3 4b: "Developer credentials may not be embedded in open source projects." Deckt sich mit der Schlüsselregel des Laufs.
- O4: "we welcome research publications related to the OpenAI API." Für geteilte Ausgaben verlangt O4 unter anderem: "Indicate that the content is AI-generated in a way no user could reasonably miss or misunderstand." Das greift erst, falls je eine Rohantwort gezeigt wird.

## 4. Personenbezug

- G1, nur für das unbezahlte Kontingent: "Do not submit sensitive, confidential, or personal information to the Unpaid Services." Trifft uns nicht, weil das Modell nur bezahlt verfügbar ist, zeigt aber, warum das Tor `personal_data in {none, officials_only}` richtig sitzt.
- G4 verbietet Inhalte, die Rechte anderer verletzen, "for example, using personal data or biometrics without legally-required consent."
- O3: "we don't allow attempts to compromise the privacy of others, including to aggregate, monitor, profile, or distribute individuals' private or sensitive information without their authorization."
- G3 5b: Für eingereichte Inhalte räumt der Nutzer Google eine Lizenz ein und sichert zu, die nötigen Rechte dafür zu haben ("you will ensure that you have the necessary rights [...] to grant us the license").

Lesart: Hinaus gehen nur ausdrücklich öffentliche Dokumente mit Kunstpersonen oder Amtsträgern, und das Tor rechnet `public` nach, statt es zu glauben. Keine der gelesenen Klauseln verbietet das Auffinden personenbezogener Angaben in solchen Dokumenten. Die Zusicherung aus G3 5b hängt an genau der Rechtsfrage, die Plan 04-05 je Quelle belegt hat.

## 5. Wer darf das Konto führen?

- G1: "Use of Google AI Studio and Gemini API is for developers building with Google AI models for professional or business purposes, not for consumer use." Dazu: "You must be 18 years of age or older to use the APIs."
- O1, Kopfzeile: "This OpenAI Services Agreement only applies to use of OpenAI's APIs [...] for customers who are businesses and developers, and does not apply to OpenAI services used by consumers or individuals unless specified above." Vertragspartner für Kunden im EWR ist "OpenAI Ireland Ltd.", es gilt irisches Recht.
- G3 kennt keine Beschränkung auf Unternehmen; O3, O4 und O5 schweigen dazu.
- G5 listet Deutschland und die Vereinigten Staaten. Ob der Wohnsitz des Kontoinhabers oder der Standort der anfragenden Maschine zählt, sagt die Seite nur für Colab ("based on the region that the Colab instance is in, not the region that the user is in"). Für einen CI-Runner schweigt sie.

Lesart: Eine Firma verlangt keiner der beiden. Beide richten sich aber an Entwickler mit beruflichem Zweck, nicht an Verbraucher; das Projekt ist ein solcher Zweck.

## 6. Was das für Plan 04-19 heißt (Owner entscheidet)

1. **`"store": false` im OpenAI-Körper**, ja oder nein. Empfehlung dieser Sitzung: ja. Es kostet nichts, und die Wiederholbarkeit kommt nach `ask_models.py` aus dem eigenen Artefakt und nicht aus der Ablage beim Anbieter.
2. **Gemini-Schlüssel aus einem Cloud-Projekt mit aktivem Abrechnungskonto.** Das Modell ist ohnehin nur bezahlt verfügbar; damit gelten die Bedingungen des bezahlten Kontingents unabhängig davon, wo der Runner steht.
3. **Dauerhafte lokale Kopie der Gemini-Antworten** trotz G3 5e, auf Grundlage der Lesart in Abschnitt 3. Das ist der einzige Punkt ohne eindeutigen Wortlaut.
4. **Holdout-Gold bleibt dauerhaft Messmaterial.** Es wird nie Trainingsmaterial, auch nicht mittelbar (Abschnitt 1, letzter Satz aus O3).

## 7. Dritter Anbieter der lokalen Probe vom 24.12.2026

Nachtrag vom 25.12.2026 (Plan 04-34, Owner-Freigabe vom 25.12.2026, Weg A). Der Mistral-Arm von `ci/annotate/probe_local.py` hat am 24.12.2026 Dokumenttext an `router.huggingface.co` geschickt; der Router gab die Anfrage an den Anbieter Mistral weiter (Anbieter im Modellnamen gepinnt: `mistralai/Mistral-Large-4-1T-A52B:mistral`). Hinausgegangen sind 3 Anfragen mit 2 verschiedenen Dokumenten des Entwicklungsteils (`de-dev-docx-bescheid-01` zweimal, `de-dev-pdf_scan-bescheid-01` einmal), öffentlich, mit Kunstpersonen, jedes durch das Tor je Datei (public, personal_data, sha256), dazu je Probe ein Schlüsselabruf bei `huggingface.co/api/whoami-v2`. Kosten laut `probe.json` 0,121766 $ aus dem Hugging-Face-Guthaben. Die Bedingungen unten wurden **erst nachträglich gelesen**, am 25.12.2026, nach beiden Proben. Der Arm ist seit Plan 04-34 entfernt; dieser Abschnitt belegt, unter welchen Bedingungen die Anfragen hinausgingen, und keine künftige Nutzung.

Zitierweise wie oben. Jede Seite wurde am 25.12.2026 abgerufen; das Fassungsdatum steht auf der Seite selbst.

| Nr | Dokument | Fassung laut Seite | Adresse |
|----|----------|--------------------|---------|
| H1 | Hugging Face Terms of Service | Effective Date: September 15, 2022 | https://huggingface.co/terms-of-service |
| H2 | Hugging Face Privacy Policy | Effective Date: March 28, 2023 | https://huggingface.co/privacy |
| H3 | Inference Providers, Security & Compliance | ohne Datum | https://huggingface.co/docs/inference-providers/security |
| H4 | Inference Providers, Pricing and Billing | ohne Datum | https://huggingface.co/docs/inference-providers/pricing |
| H5 | Inference Providers, Liste der Anbieter | ohne Datum | https://huggingface.co/docs/inference-providers/providers |
| M1 | Mistral AI Commercial Terms of Service | Effective: September 25, 2026 | https://legal.mistral.ai/terms/commercial-terms-of-service |
| M2 | Mistral AI Privacy Policy | Effective: September 3, 2026 | https://legal.mistral.ai/terms/privacy-policy |
| M3 | Mistral AI Partner-served deployment terms | Effective: May 28, 2026 | https://legal.mistral.ai/terms/partner-served-deployment-terms |
| M4 | Mistral AI Usage Policy | Effective: June 11, 2026 | https://legal.mistral.ai/terms/usage-policy |

**Welcher Vertrag galt.** H4: "Hugging Face charges you the same rates as the provider, with no additional fees. We just pass through the provider costs directly." H5 führt Mistral als Anbieter mit dem Kürzel ":mistral" und verlinkt dessen Datenschutzerklärung. M3 regelt Modelle "provided by Mistral AI [...] through: Our cloud provider partners [...] on the Cloud Provider's infrastructure [...] or your infrastructure", also fremde Infrastruktur. Lesart: Unser Konto und unser Schlüssel liegen bei Hugging Face (H1), abgerechnet wurde über Hugging Face (H4), gerechnet hat Mistral auf eigener Infrastruktur (`:mistral`). M3 trifft diesen Weg nach seinem Wortlaut nicht, weil keine Partner-Infrastruktur beteiligt war. Ob M1 uns unmittelbar bindet oder nur Hugging Face als Kunden von Mistral, sagt keine der gelesenen Seiten; das bleibt offen.

**Auszeichnungen als Gegenprobe.** M1 3.3: "To the extent permitted by applicable law, Customer may not use image Outputs to develop or train any image generation product that competes with a Mistral AI Product." Eine weitere Beschränkung der Ausgaben fand sich in M1 nicht. H1 schweigt zu Evaluation und Benchmark. Lesart: Für Textausgaben als Gegenprobe einer Messung steht in M1 und H1 kein Verbot; die Hausregel "nie Trainingsdaten" aus Abschnitt 1 bleibt ohnehin.

**Aufbewahrung und Training.**

- H3: "Hugging Face does not store any user data for training purposes. We do not store the request body or response when routing requests through Hugging Face. Logs are kept for debugging purposes for up to 30 days, but no user data or tokens are stored." Und: "For more information on how your data is handled, please refer to the Data Security Policies of each provider."
- M1 4.1: Lizenz an Customer Data und Outputs "for the purposes of (a) providing, maintaining, and optimizing the Mistral AI Products, which includes debugging, assessing, reviewing, and correcting the performance of the Mistral AI Products but excludes model training".
- M1 4.2: "Mistral AI will not use Customer Data or Outputs to train its artificial intelligence models except (a) when you (i) opted-in to training on a Mistral AI Product set to opt-out by default or (ii) have not opted-out of training on a Mistral AI Product set to opt-in by default, (b) when Customer or an End User provides Feedback to Mistral AI, (c) as otherwise may be provided in an Order Form or (d) when Customer uses Labs or Preview Models."
- M2: "Except for specific APIs, we keep your Input and Output for the period necessary to generate the Output and then for thirty (30) rolling days to monitor abuse (unless zero data retention is activated)."

Lesart: Bei Hugging Face bleibt nach H3 vom Anfragekörper nichts liegen. Bei Mistral liegen Eingabe und Ausgabe nach M2 bis 30 Tage zur Missbrauchsprüfung, für unsere Anfragen also längstens bis zum 23.01.2027. Ob für den Weg über den Router eine der Ausnahmen aus M1 4.2 greift (Opt-in, Vorschaumodell), lässt sich aus den Seiten nicht ablesen; ein Opt-in wurde von uns nicht erklärt, und das Modell ist kein als "labs" gekennzeichnetes.

**Personenbezug.** M1 3.2: Customer "represents and warrants that Customer has and will maintain all rights, licenses, and permissions required to provide such Customer Data to the Mistral AI Products." M4: "Generating content that invades or violates the privacy of others is prohibited." M1 12.3: "If Customer uses the Mistral AI Products on Mistral Infrastructure, Mistral AI may Process Personal Data on behalf of Customer as a Data Processor." H2: "If you decide to share your information or content publicly, and if you decide to include Personal Information, you understand that anyone may view this information." Lesart: Hinausgegangen sind nur öffentliche Dokumente mit Kunstpersonen; die Zusicherung aus M1 3.2 hängt wie G3 5b an der Rechtslage je Quelle aus Plan 04-05.

**Kontoart.** H1: "'User' refers to the individual person, company or organization that accesses, receives, or uses the Services." M1: "If you are an individual consumer, please reference the Terms of Service (EU Consumer) or Terms of Service (Consumers Outside of the EU) [...] for the general terms applicable to your personal use of the Mistral AI Products." Lesart: Hugging Face verlangt keine Firma; für den Weg über Hugging Face war das Konto bei Hugging Face maßgeblich, nicht ein eigenes Konto bei Mistral.

**Nicht gelesen.** Die Seite des Anbieters Mistral in der Dokumentation der Inference Providers (`/docs/inference-providers/providers/mistral` antwortete am 25.12.2026 mit 404), Mistral Data Processing Addendum, Mistral Additional Product Terms, die Verbraucherbedingungen von Mistral, Hugging Face Content Policy. Eine Seite, die sagt, welche Bedingungen von Mistral für Anfragen über den Router gelten, wurde nicht gefunden.

## Nicht gelesen, obwohl verwiesen

Google Data Processing Addendum for Products Where Google is a Data Processor, Google Controller-Controller Data Protection Terms, Google API Services User Data Policy, OpenAI Data Processing Addendum, OpenAI Terms of Use, "Troubleshoot Google AI Studio". Die angekündigte Neufassung von G4 zum 5. Januar 2027 wurde nur in der Vorschau angesehen; liegt der Lauf nach diesem Datum, G4 neu lesen.

Die Antwortform und die Schemaannahme beider Schnittstellen (04-17-SUMMARY Punkte 1 und 2) sind eine eigene Prüfung und stehen nicht hier.

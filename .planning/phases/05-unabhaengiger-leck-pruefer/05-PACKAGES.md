# Paket-Nachweis der Phase 5

Geprüft am 31.12.2026 an PyPI (JSON-Schnittstelle, Herkunftsnachweis), bei OSV und am heruntergeladenen Rad.

## Laufzeitpakete des Prüfers

| Paket | Fassung | Veröffentlicht | Lizenz | Rolle | Freigabe | OSV für diese Fassung |
|---|---|---|---|---|---|---|
| pypdfium2 | 5.15.2 | 09.11.2026 | BSD-3-Clause, Apache-2.0, dazu die Lizenzen der gebündelten Bibliotheken | dritte Textmaschine und Renderer | D-05-08, Owner 30.12.2026 | keine |
| pypdf | 7.2.0 | 26.11.2026 | BSD-3-Clause | Textmaschine A | 04-01, Owner 18.12.2026 | keine |
| pdfminer.six | 20260107 | 07.01.2026 | MIT | Textmaschine B | 04-01, Owner 18.12.2026 | keine |
| rapidfuzz | 3.14.6 | 30.08.2026 | MIT | unscharfer Abgleich | 04-01, Owner 18.12.2026 | keine |

Positivkontrolle der OSV-Abfrage: dieselbe Abfrage nennt für pdfminer.six 20221105 vier und für cryptography 41.0.0 zwanzig Einträge. Eine leere Antwort heißt also wirklich "nichts gemeldet".

## pypdfium2 5.15.2

- Quelle: github.com/pypdfium2-team/pypdfium2, Python ab 3.6, keine Abhängigkeiten, nicht zurückgezogen.
- Lizenzfeld bei PyPI wörtlich: `BSD-3-Clause, Apache-2.0, dependency licenses`. Der letzte Teil meint die in PDFium eingebauten Bibliotheken, deren Texte im Rad unter `BUILD_LICENSES/` liegen. "GPL" kommt dort in fünf Dateien vor. Für die Linux-Räder mit glibc sind es nur die LLVM-Ausnahme, die ausdrücklich mit GPLv2 verträglich ist, und der Autoconf-Hinweis in ICU. Die Dateien `android/libunwind.txt` und `cibw_musl/libgcc_and_libstdc++.txt` gehören zu Rädern, die wir nicht ausliefern.
- Räder, selbst heruntergeladen und nachgerechnet, Größe und sha256 stimmen mit der Registry überein:

| Architektur | Rad | Größe | sha256 |
|---|---|---|---|
| x86_64 | `pypdfium2-5.15.2-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl` | 4.020.833 Byte | `dc31aea5b0fb9fefc9b537a65f4113980b2c40798445736a7e6565bc85161e37` |
| aarch64 | `pypdfium2-5.15.2-py3-none-manylinux_2_17_aarch64.manylinux2014_aarch64.whl` | 3.887.212 Byte | `dd46e93c0c3a73f6cea8489baff6d77a5d0759dd53fbbce0aeb49c91830176fc` |

- Das Rad bringt vier oberste Pakete mit, nicht zwei:

| Paket | Inhalt |
|---|---|
| `pypdfium2` | Hilfsschicht |
| `pypdfium2_raw` | Bindung und die Binärdatei `libpdfium.so` |
| `pypdfium2_cfg` | Einstellungen, liest selbst keine Datei |
| `pypdfium2_cli` | Kommandozeile, liest Dateien über `pypdfium2` |

Dazu legt es den Befehl `pypdfium2` im venv an. Wo die Server-Grenze Parser sperrt, gehören alle vier Namen hinein.

## PDFium

- **Herkunft, Berichtigung:** Recherche und Plan nennen `github.com/bblanchon/pdfium-binaries` als Quelle der Binärdatei. Für diese Fassung stimmt das nach den Angaben im Rad nicht: `pypdfium2_raw/version.json` trägt in beiden Linux-Rädern `"origin": "sourcebuild-toolchained"`. Laut README ist das ein eigener Bau aus dem PDFium-Quellbaum mit der Werkzeugkette von Google. Die am 17.12.2026 gemessene Zeichenkette, auf die sich D-05-04 stützt, enthielt diesen Zusatz schon.
- **Was belegt ist:** PyPI führt für beide Räder einen Herkunftsnachweis. Er nennt als Veröffentlicher das Repository `pypdfium2-team/pypdfium2`, Ablauf `main.yaml`, Umgebung `release`, und genau die beiden sha256 oben. Die Signatur selbst wurde hier nicht nachgerechnet.
- **Was nicht belegt ist:** dass die Binärdatei Byte für Byte aus dem PDFium-Quellbaum entsteht. Es bleibt eine vorgebaute Fremdbinärdatei.
- **Sicherungen nach D-05-04:**
  1. Fassung exakt gepinnt in `backend/pyproject.toml`.
  2. sha256 je Rad in `backend/uv.lock`, für beide Architekturen als eigener Testfall.
  3. `PDFIUM_INFO` wird zur Laufzeit gelesen und kommt in den Prüfsatz (05-21, 05-12).
  4. Das Kind läuft im Jail mit `deny_connect` und Landlock (Profile aus 05-01).

## Mitgezogen

pdfminer.six verlangt `cryptography` und `charset-normalizer` zwingend.

| Paket | Fassung | Lizenz | über | in der Laufzeit | OSV für diese Fassung |
|---|---|---|---|---|---|
| cryptography | 50.0.2 | Apache-2.0 oder BSD-3-Clause | pdfminer.six | neu | keine |
| cffi | 2.1.1 | MIT-0 | cryptography | neu | keine |
| pycparser | 3.12 | BSD-3-Clause | cffi | neu | keine |
| charset-normalizer | 3.5.2 | MIT | pdfminer.six | war schon da (requests, niquests) | keine |

Der Plan nannte `pycparser` nicht. Es kommt über cffi zwingend mit.

Kein Produktmodul importiert eines dieser vier Pakete.

Antwort des Owners (D-05-13, 30.12.2026) auf die Frage "Darf `cryptography` als mitgezogenes Paket von `pdfminer.six` in den ausgelieferten Container der PII-App?", wörtlich: "Ja". Als direkter Eintrag bleibt es in der dev-Gruppe.

## Gemessen

Am 31.12.2026 mit dem Paket aus `uv.lock` gelesen (Windows, Python 3.13):

- `pypdfium2.version.PDFIUM_INFO`: `159.0.8149.0@sourcebuild-toolchained`
- `pypdfium2.version.PYPDFIUM_INFO`: `5.15.2`

Das ist die Fassung aus D-05-04. `version.json` in den beiden Linux-Rädern nennt dieselbe Fassung und dieselbe Herkunft, dort ist sie noch nicht ausgeführt. Der Wert steht nirgends im Code fest, der Prüfer liest ihn zur Laufzeit.

Unterschied in `uv.lock`: neu ist nur pypdfium2 5.15.2 mit 22 Rädern und dem Quellpaket. Alle 23 sha256 und Größen stimmen mit der Registry überein. Kein anderes Paket hat Fassung oder Dateien geändert, `exclude-newer` steht weiter auf 08.12.2026.

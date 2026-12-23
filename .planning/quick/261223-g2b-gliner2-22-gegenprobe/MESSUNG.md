# Erkennungs-Gegenprobe gliner2 2.1.0 gegen 2.2.0 (23.12.2026)

Owner-Freigabe: 2.2.0 nur bei gruener Gegenprobe (23.12.). Urteil: GRUEN. Pin-Commit f87c6fa.

## Aufbau
Gepaartes A/B im Scratch auf IDENTISCHER venv (torch 2.15.0+cpu, transformers 5.27.0, Python 3.13.13), identische Gewichte (HF-Commit 1cb41660, sha256 via ci/fetch_models.py, Exit 0), nur gliner2 gewechselt. Referenz-Harness: Spike pii-spike-2026-11-06 (run_system.py, Gold in data/*.jsonl); das Repo selbst faehrt bewusst noch keine modellfahrende Korpusmessung (kommt mit dem Detection-Worker). Vorher-Basis selbst gemessen, nicht abgeschrieben; Determinismus je Version per Wiederholungslauf belegt.

## Ergebnis Zahl fuer Zahl
- 7 Datensaetze, 2969 Dokumente (synth_de 90, LER 831, GermEval 800, synth_en 24, wikiner_en 600, synth_fr 24, wikiner_fr 600): 2965 Span- und Score-identisch.
- 4 Abweichungen (alle synth_de, street_address): 2.2.0 laesst je genau ein abschliessendes "\n" weg; das Gold endet in allen 4 Faellen exakt am 2.2.0-Ende. Strikt besser, kein PII-Zeichen verloren (preds_diff.json, cases.json hier im Ordner).
- eval_all.json (Recall exakt/Ueberlappung, Leckrate, je Label, 21 Ergebnisse): byteidentisch (eval_diff leer).
- Offline: beide Staende unter HF_HUB_OFFLINE=1 fehlerfrei, gleiche 5 Modelldateien, kein Nachladen; offline_stack.py beidseitig identisch (email=true, person=true, net_events=0).
- Speicher peak_wset 2909-2913 MB (Korpus) bzw. 2960-2964 MB (Probe) beidseitig; Load 12,91/12,94 s, Inferenz wikiner_fr 199,7/189,7 s (sauberes Leerlauf-Paar; fruehere 296 s waren Parallellast, nachgemessen).
- DeprecationWarnings: Suite erzwingt error::DeprecationWarning und ist gruen; PYTHONWARNINGS-stderr beider Staende identisch. Release-Notes-Risiken (#209 Teilwort-Spans, #201 End-Offsets, numeric drift) damit empirisch abgedeckt.
- Gates beidseitig: pytest 4547 passed 378 skipped Exit 0; ruff, ruff format (230 ok), pyright latest 0, vulture leer. uv lock bewegte genau 1 Paket (gliner2); exclude-newer 2026-12-08 blockiert nicht (Upload 2026-11-20); Extra disentangled-flash wird nicht gezogen.

## Befunde
- Einmaliger Segfault (0xC0000005) eines 2.1.0-Probe-Laufs direkt nach venv-Paketwechsel, ohne out.json, nicht reproduzierbar (3/3 Wiederholungen gruen; 1 von 9 Laeufen auf 2.1.0, 0 von 7 auf 2.2.0). Kein gewerteter Lauf betroffen. Einordnung: Umgebungs-Flake beim nativen Laden unter Windows.
- Luecke fuers Protokoll: committete modellfahrende Korpusmessung fehlt weiterhin bewusst (geplant mit dem Detection-Worker).
- Playwright-Pin 1.66.0 gehoert auf den PR-19-Branch (package.json+Lock+Konstante gemeinsam), nicht auf main: Konstante allein waere rot (test_playwright_contract.py Z. 214-217).

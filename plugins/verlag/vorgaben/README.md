# Vorgaben der Plattformen

Je Plattform eine Datei `<plattform>.yml` mit **Quelle** (`quellen`, https-Adressen) und **Prüfdatum** (`geprueft`, `status`).
`status: geprueft` ist erst erlaubt, wenn die Werte aus den Quellseiten abgeglichen sind und `geprueft: JJJJ-MM-TT` steht;
bis dahin gilt `ungeprueft`, und die Prüfung meldet nur Hinweise. Nach zwölf Monaten meldet die Prüfung, die Quelle neu abzugleichen.

Felder: `druck` (`seiten` mit `min`, `max`, `teilbar_durch`, `format_mm` als Bereich oder `formate_mm` als Liste, `beschnitt_mm`, `beschnitt_seiten` (3 = oben, unten, außen; 4 = rundum), `bildaufloesung_dpi`, `schriften`, `papier_mm_je_seite`, `ruecken_text_ab_seiten`, `umschlag_dpi`, `dateigroesse_max_mb`, `ruecken: nur_rechner`), `ebook` (`format`, `version`, `dateigroesse_max_mb`), `metadaten` (`titel_max`, `beschreibung_max`, `stichworte_max`, `stichwort_laenge_max`, `kategorien_max`). Fehlende Felder heißen: keine Vorgabe hinterlegt, nicht geprüft.

Neue Plattform: Datei anlegen, Name = `plattform`; `python -m unittest discover -s plugins/verlag/tests` prüft Quelle und Status.

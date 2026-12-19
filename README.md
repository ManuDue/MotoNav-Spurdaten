# MotoNav-Spurdaten

Spurangaben aus OpenStreetMap (`turn:lanes`, `destination:lanes`) für Deutschland, die 16 Bundesländer, Österreich, die Schweiz und Liechtenstein. Die Dateien liegen im Release [`lanes-data`](../../releases/tag/lanes-data). Ein Workflow erneuert sie jeden Monat am 5.; den aktuellen Datenstand zeigt [STAND.md](STAND.md).

## Format

Je Region eine Datei `lanes-<region>.jsonl.gz`: gzip-gepackter Text mit einem JSON-Objekt pro Zeile. Die erste Zeile nennt Region, Datenstand und Zahl der Wege. Jede weitere Zeile ist ein Weg mit OSM-Nummer (`id`), Tags (`t`) und Verlauf (`g`, Breite und Länge).

## Quelle und Lizenz

Daten © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright), entnommen aus den Auszügen der [Geofabrik](https://download.geofabrik.de).

Die Dateien stehen unter der [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Wer sie nutzt, muss OpenStreetMap als Quelle nennen und abgeleitete Datenbanken, die öffentlich genutzt werden, ebenfalls unter der ODbL anbieten.

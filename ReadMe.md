# Handschriften-Register-Enrichment

Automatisierte Anreicherung von Registertabellen aus OCR-erfassten Handschriftenkatalogen mit Entitätsklassifikation und Wikidata-Verknüpfung.

## Überblick

Das Handschriftenportal verfügt über Register von mehreren hundert digitalisierten Katalogen. Diese Pipeline klassifiziert jeden Registereintrag in semantische Kategorien und verknüpft sie mit Wikidata-Identifiern.

### Kategorien

| Kürzel | Bedeutung | Beispiele |
|--------|-----------|-----------|
| PER | Person | Heinrich von Veldeke, Reinbot von Durne |
| GEO | Ort | München, Regensburg, Tegernsee |
| SOZ | Institution | Benediktiner, Augustinerchorherren |
| SBG | Sachbegriff | Datierung, Schreibsprachen, Buchschmuck |
| TIT | Titel/Werk | Wartburgkrieg, Passional, Väterbuch |

### Besonderheit

Kombinierte Einträge wie "München, Franziskaner" werden automatisch aufgetrennt in:
- GEO: München
- SOZ: Franziskanerkloster München

## Installation

```bash
pip install pandas openpyxl anthropic requests
```

## Konfiguration

API-Key als Umgebungsvariable setzen:

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
```

## Verwendung

### Schritt 1: Klassifikation

```bash
python klassifikation.py
```

Eingabe: `M_SB_Kat_5_8_KRZ_Schritt_1.xlsx`
Ausgabe: `schritt1_klassifiziert.csv`, `schritt1_klassifiziert.xlsx`

### Schritt 2: Wikidata-Verknüpfung

```bash
python wikidata_reconciliation.py
```

Eingabe: `schritt1_klassifiziert.csv`
Ausgabe: `schritt1_mit_wikidata.csv`, `schritt1_mit_wikidata.xlsx`

## Architektur

### Prinzip

Python übernimmt ausschließlich die technische Infrastruktur: Dateikonvertierung, API-Aufrufe und Ergebnis-Parsing. Alle semantischen Entscheidungen trifft das Sprachmodell. Regelbasierte Ansätze mit Pattern-Matching wurden bewusst verworfen, da sie bei historischen Namensformen und mehrdeutigen Begriffen versagen.

### Modell

Claude Haiku 4.5 (`claude-haiku-4-5-20251001`) bietet die beste Kosten-Effizienz bei ausreichender Qualität für diese Klassifikationsaufgabe.

### Verarbeitung

Die Tabellen werden in Abschnitten von fünfzig Zeilen verarbeitet. Dies gewährleistet Fehlertoleranz und vermeidet Ausgabelimits. Jeder Eintrag erhält einen Konfidenzwert für gezielte Nachprüfung.

## Wikidata-Typen

Verifizierte Q-Nummern für die Reconciliation:

| Kategorie | Wikidata-Typen |
|-----------|----------------|
| PER | Q5 (human), Q13127686 (mythical character) |
| GEO | Q515 (city), Q486972 (human settlement) |
| SOZ | Q44613 (monastery), Q116214645 (Benedictine monastery) |
| TIT | Q7725634 (literary work), Q37484 (epic), Q185363 (chronicle), Q208628 (hagiography) |

## Dateien

| Datei | Beschreibung |
|-------|--------------|
| `klassifikation.py` | Hauptskript für Entitätsklassifikation |
| `wikidata_reconciliation.py` | Skript für Wikidata-Verknüpfung |
| `CLAUDE.md` | Projektdokumentation für KI-Assistenten |
| `ZUSAMMENFASSUNG.md` | Detaillierte Arbeitsschritte |

## Ergebnisse

Der Beispielkatalog mit knapp zweitausend Einträgen wurde erfolgreich verarbeitet. Die überwiegende Mehrheit der Klassifikationen erreichte hohe Konfidenz. Bei der Wikidata-Verknüpfung werden nur Einträge mit absoluter Sicherheit verknüpft, um falsche Zuordnungen zu vermeiden.

Erfolgreiche Verknüpfungen im Testlauf:
- Regensburg, München, Heidingsfeld (Orte)
- Heinrich von Veldeke, Reinbot von Durne, Klingsor (Personen)

## Lizenz

MIT

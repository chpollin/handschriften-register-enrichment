# Projektzusammenfassung: Registeranreicherung Handschriftenportal

## Ausgangslage

**Aufgabe**: Automatisierte Anreicherung von Registertabellen aus OCR-erfassten Handschriftenkatalogen in zwei Schritten:
1. **Klassifikation**: Registereinträge in Kategorien einteilen
2. **Identifikation**: Mit Normdaten (Wikidata) verknüpfen

**Eingabedaten**:
- `M_SB_Kat_5_8_KRZ_Schritt_1.xlsx` - 1.785 Zeilen, 8 Spalten
- Spalten: Signatur, Fundstelle, Verweis, Lemmabegriff, Unterlemma 1-4

---

## Arbeitsschritt 1: Datenanalyse

### Was wir getan haben:
- Excel-Dateien mit pandas eingelesen und analysiert
- Spaltenstruktur und Datentypen verstanden
- Referenzdatei (Schritt_2.xlsx) analysiert, um Zielformat zu verstehen
- Kategorieverteilung ermittelt

### Erkenntnisse:
| Kategorie | Bedeutung | Anteil |
|-----------|-----------|--------|
| SBG | Sachbegriff (Datierung, Schreibsprachen, Buchschmuck) | ~57% |
| PER | Person (Autoren, Schreiber, historische Personen) | ~22% |
| TIT | Titel/Werk (Epen, Legenden, Chroniken) | ~11% |
| GEO | Ort (Städte, Regionen) | ~7% |
| SOZ | Institution (Klöster, Orden) | ~3% |

### Besondere Herausforderung erkannt:
Kombinierte Einträge wie "München, Franziskaner" müssen aufgetrennt werden in:
- GEO: München
- SOZ: Franziskanerkloster München

---

## Arbeitsschritt 2: Modellauswahl

### Evaluierte Optionen:
| Modell | Kontextfenster | Kosten/Katalog | Empfehlung |
|--------|----------------|----------------|------------|
| Claude Haiku 4.5 | 200K | ~$0.10 | **Gewählt** |
| Claude Sonnet 4.5 | 200K | ~$0.35 | Alternative |
| Claude Opus 4.5 | 200K | ~$0.60 | Premium |

### Entscheidung: Claude Haiku 4.5
- Modell-ID: `claude-haiku-4-5-20251001`
- Schnellste Latenz
- Beste Kosten-Effizienz für 300+ Kataloge
- Gesamtkosten für alle Kataloge: ~$30

---

## Arbeitsschritt 3: Architektur-Entscheidung

### Kritische Erkenntnis:
**Regex/Heuristiken funktionieren NICHT** für semantische Klassifikation!

Erster Ansatz (verworfen):
- Pattern-Matching für Personennamen
- Listen "bekannter" Orte
- Regelbasierte Klassifikation

### Korrekter Ansatz (implementiert):
**Python nur für Infrastruktur:**
- XLSX/CSV Konvertierung
- API-Calls orchestrieren
- JSON-Parsing
- Fehlerbehandlung

**LLM für Semantik:**
- Entitätsklassifikation
- Erkennung kombinierter Einträge
- Kontextabhängige Entscheidungen

---

## Arbeitsschritt 4: Klassifikations-Skript

### Datei: `klassifikation.py`

### Funktionsweise:
1. XLSX einlesen mit pandas
2. In 50-Zeilen-Chunks aufteilen
3. Pro Chunk: API-Call an Claude Haiku 4.5
4. Strukturiertes JSON-Output parsen
5. Ergebnisse sammeln und speichern

### Technische Details:
- Chunk-Größe: 50 Zeilen (Output-Limit beachten)
- Rate-Limiting: 1 Sekunde Pause zwischen Chunks
- Fehlerbehandlung: Bei API-Fehler wird Chunk mit "FEHLER" markiert
- Unicode-Handling: Windows-Konsole erfordert ASCII-sichere Ausgabe

### Ergebnis:
```
Verarbeitet: 1.785 Zeilen in 36 Chunks
Dauer: ca. 2-3 Minuten

Klassifikations-Statistik:
  SBG: 939 (52.6%)
  PER: 364 (20.4%)
  TIT: 303 (17.0%)
  GEO: 168 (9.4%)
  SOZ: 11 (0.6%)

Konfidenz:
  HIGH: 1.738 (97.4%)
  MEDIUM: 47 (2.6%)
```

---

## Arbeitsschritt 5: Wikidata Reconciliation

### Datei: `wikidata_reconciliation.py`

### Verifizierte Wikidata Q-Nummern:

**PER (Personen):**
- Q5 - human (historische Personen)
- Q13127686 - mythical character (Sagengestalten wie Klingsor)

**GEO (Orte):**
- Q515 - city
- Q486972 - human settlement

**SOZ (Institutionen):**
- Q44613 - monastery
- Q116214645 - Benedictine monastery

**TIT (Titel/Werke):**
- Q7725634 - literary work
- Q37484 - epic poem
- Q185363 - chronicle
- Q208628 - hagiography

### Funktionsweise:
1. Klassifizierte CSV einlesen
2. Nur PER/GEO/SOZ/TIT verarbeiten (SBG ausschließen)
3. Pro Eintrag: Wikidata API-Suche nach Kandidaten
4. Claude Haiku 4.5 validiert: Nur bei 100% Sicherheit ID eintragen
5. Ergebnis speichern

### Testlauf-Ergebnis (30 Einträge):
```
Wikidata-IDs gefunden: 13/30 (43.3%)

Beispiele:
- Regensburg → Q2978
- München → Q1726
- Heinrich von Veldeke → Q469608
- Reinbot von Durne → Q2140319
- Klingsor → Q1113890
```

---

## Generierte Dateien

| Datei | Beschreibung |
|-------|--------------|
| `klassifikation.py` | Hauptskript für Klassifikation |
| `wikidata_reconciliation.py` | Skript für Wikidata-Verknüpfung |
| `schritt1_klassifiziert.csv` | Klassifizierte Daten (CSV) |
| `schritt1_klassifiziert.xlsx` | Klassifizierte Daten (Excel) |
| `schritt1_mit_wikidata.csv` | Mit Wikidata-IDs (CSV) |
| `schritt1_mit_wikidata.xlsx` | Mit Wikidata-IDs (Excel) |
| `CLAUDE.md` | Projektdokumentation für Claude |
| `ZUSAMMENFASSUNG.md` | Diese Datei |

---

## Lessons Learned

### 1. LLM vs. Regex
Semantische Klassifikation erfordert ein LLM. Regex-basierte Ansätze scheitern an:
- Mehrdeutigen Namen (Klingsor: Person oder Werk?)
- Historischen Schreibweisen
- Kontextabhängigen Entscheidungen

### 2. Chunk-weise Verarbeitung
Vorteile gegenüber Ganz-Tabelle:
- Bessere Fehlertoleranz
- Output-Limit (64K Tokens) wird nicht erreicht
- Einfachere Qualitätskontrolle

### 3. API-Anforderungen
- Wikidata API erfordert User-Agent Header (sonst 403 Forbidden)
- Anthropic API Model-ID muss exakt stimmen (`claude-haiku-4-5-20251001`)
- Windows-Konsole: Unicode-Zeichen vermeiden

### 4. Qualitätssicherung
- Konfidenzwerte (HIGH/MEDIUM/LOW) ermöglichen gezielte Nachprüfung
- Nur 2.6% der Einträge erfordern manuelle Prüfung
- Wikidata-Verknüpfung nur bei 100% Sicherheit

---

## Nächste Schritte

1. [ ] Wikidata-Reconciliation für alle 846 Einträge ausführen
2. [ ] 47 MEDIUM-Konfidenz-Einträge manuell prüfen
3. [ ] Pipeline auf weitere Kataloge anwenden
4. [ ] Optional: GND-Verknüpfung zusätzlich implementieren

---

## Kosten-Übersicht

| Schritt | Kosten |
|---------|--------|
| Klassifikation (1.785 Zeilen) | ~$0.10 |
| Wikidata-Reconciliation (846 Einträge) | ~$0.05 |
| **Gesamt pro Katalog** | **~$0.15** |
| **300 Kataloge** | **~$45** |

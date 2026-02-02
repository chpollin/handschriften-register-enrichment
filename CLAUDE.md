# Projekt: Registeranreicherung Handschriftenportal

## Projektübersicht

Dieses Projekt dient der automatisierten Anreicherung von Registertabellen aus OCR-erfassten gedruckten Handschriftenkatalogen. Das Handschriftenportal verfügt über Register von über 300 Katalogen, die in zwei Schritten verarbeitet werden sollen.

---

## Datenstruktur

### Eingabedaten (Schritt 1)

| Spalte | Beschreibung | Beispiel |
|--------|--------------|----------|
| Signatur | Handschriften-Signatur | Cgm 5249(10 |
| Fundstelle | Seitenzahl/Position | 2 |
| Verweis | Ja/Nein | Nein |
| Lemmabegriff | Haupteintrag (zu klassifizieren) | Heidingsfeld, Benediktinerinnen |
| Unterlemma 1-4 | Hierarchische Unterbegriffe | 14. Jh., Anfang |

### Ausgabedaten (Schritt 2)

Zusätzliche Spalten nach Klassifikation:
- `Kategorie_1`, `Wert_1` - Primäre Klassifikation
- `Kategorie_2`, `Wert_2` - Sekundäre (bei aufgetrennten Einträgen)
- `GNDID_1`, `GNDID_2` - Normdaten-IDs (Schritt 2)
- `Konfidenz` - HIGH/MEDIUM/LOW

---

## Kategorien

| Kürzel | Bedeutung | Erkennungsmerkmale | Beispiele |
|--------|-----------|-------------------|-----------|
| **PER** | Person | "Nachname, Vorname", "von Ort", Titel wie Frater/Meister | Reuß, Friedrich Anton; Heinrich von Veldeke |
| **GEO** | Ort | Bekannte Ortsnamen, Endungen auf -burg/-dorf/-heim | München, Regensburg, Kitzingen |
| **SOZ** | Institution | Ordensnamen, "Kloster", "Verein" | Benediktiner, Historischer Verein |
| **SBG** | Sachbegriff | Datierung, Schreibsprachen, Buchschmuck etc. | Datierung der Fragmente, Initialen |
| **TIT** | Titel/Werk | In Guillemets «», Endungen -legende/-chronik/-buch | «Wartburgkrieg», Aegidiuslegende |

### Verteilung im Beispielkatalog

- SBG: 57% (1.008 Einträge)
- PER: 22% (389 Einträge)
- TIT: 11% (196 Einträge)
- GEO: 7% (122 Einträge)
- SOZ: 3% (48 Einträge)

---

## Besondere Verarbeitungslogik

### Kombinierte Einträge auftrennen

Einträge im Format "Ort, Institution" werden in zwei Entitäten aufgetrennt:

| Original | Kategorie_1 | Wert_1 | Kategorie_2 | Wert_2 |
|----------|-------------|--------|-------------|--------|
| Heidingsfeld, Benediktinerinnen | GEO | Heidingsfeld | SOZ | Benediktinerinnenkloster Heidingsfeld |
| München, Franziskaner | GEO | München | SOZ | Franziskanerkloster München |
| Rohr, Benediktiner | GEO | Rohr | SOZ | Benediktinerkloster Rohr |

### Erkennungsmuster für Orden/Institutionen

```
Benediktiner, Augustiner, Franziskaner, Dominikaner, Zisterzienser,
Prämonstratenser, Kartäuser, Karmeliter, Jesuiten, Birgitten,
Chorherren, Chorfrau, Kanonissen
```

---

## Technische Umsetzung

### Modell: Claude Haiku 4.5

| Eigenschaft | Wert |
|-------------|------|
| Modell-ID | `claude-haiku-4-5-20251001` |
| Kontextfenster | 200K Tokens |
| Kosten Input | $1 / MTok |
| Kosten Output | $5 / MTok |
| Kosten pro Katalog | ~$0.10 |
| Gesamtkosten (300 Kataloge) | ~$30 |

### Architektur-Prinzip

**Python nur für Infrastruktur:**
- XLSX/CSV Konvertierung
- API-Calls orchestrieren
- JSON-Parsing
- Fehlerbehandlung

**LLM für Semantik:**
- Entitätsklassifikation (PER/GEO/SOZ/SBG/TIT)
- Erkennung kombinierter Einträge
- Kontextabhängige Entscheidungen
- Historische Namen und Schreibweisen

**NICHT mit Regex/Heuristiken:**
- Keine Pattern-Matching für Kategorien
- Keine Listen "bekannter" Orte/Personen
- Keine regelbasierte Klassifikation

### Verarbeitungsstrategie

**Chunk-weise API-Calls** (50 Zeilen pro Call):
1. XLSX einlesen mit pandas
2. In 50-Zeilen-Chunks aufteilen
3. Pro Chunk: API-Call an Claude Haiku 4.5
4. JSON-Response parsen
5. Ergebnisse sammeln
6. Als CSV und XLSX speichern

**Vorteile:**
- Bessere Fehlertoleranz (nur betroffener Chunk wiederholen)
- Output-Limit (64K Tokens) wird nicht erreicht
- Rate-Limiting einfach handhabbar

---

## Dateien im Projekt

| Datei | Beschreibung |
|-------|--------------|
| `M_SB_Kat_5_8_KRZ_Schritt_1.xlsx` | Eingabe: Rohe Registertabelle |
| `M_SB_Kat_5_8_KRZ_Schritt_2.xlsx` | Referenz: Bereits klassifizierte Tabelle |
| `schritt1_input.csv` | CSV-Export der Eingabedaten |
| `schritt1_klassifiziert_test.csv` | Testlauf: Erste 50 Zeilen klassifiziert |
| `klassifikation.py` | Python-Skript für regelbasierte Klassifikation |
| `task.md` | Originale Aufgabenstellung |

---

## Arbeitsweise in diesem Projekt

### 1. Analyse zuerst
- XLSX-Dateien mit pandas einlesen
- Spaltenstruktur und Datentypen verstehen
- Verteilung der Kategorien analysieren

### 2. Regelbasierte Vorverarbeitung
- Eindeutige Muster (Guillemets, Sachbegriffe) automatisch erkennen
- Kombinierte Einträge nach Mustern auftrennen
- Konfidenzwerte vergeben

### 3. LLM für schwierige Fälle
- Einträge mit LOW-Konfidenz prüfen
- Kontextabhängige Entscheidungen (Person vs. Ort)
- Historische Namen und Schreibweisen

### 4. Qualitätssicherung
- HIGH-Konfidenz: Automatisch akzeptieren (~70-80%)
- MEDIUM-Konfidenz: Stichprobenprüfung
- LOW-Konfidenz: Manuelle Prüfung erforderlich

---

## Bekannte Schwierigkeiten

1. **Encoding**: OCR-Daten enthalten oft fehlerhafte Umlaute (ö→�)
2. **Historische Schreibweisen**: "Reu�" statt "Reuß"
3. **Mehrdeutige Namen**: "Klingsor" - Person oder Werk?
4. **Autor vs. Werk**: "Reinbot von Durne, Hl.Georg" - Person mit Werk als Unterlemma

---

## Ergebnis Schritt 1 (Klassifikation)

**Erfolgreich verarbeitet: 1.785 Zeilen**

| Kategorie | Anzahl | Prozent |
|-----------|--------|---------|
| SBG | 939 | 52.6% |
| PER | 364 | 20.4% |
| TIT | 303 | 17.0% |
| GEO | 168 | 9.4% |
| SOZ | 11 | 0.6% |

**Konfidenz:**
- HIGH: 97.4%
- MEDIUM: 2.6%

---

## Nächste Schritte

1. [x] Python-Skript mit Claude Haiku 4.5 API fertigstellen
2. [x] Alle 1.785 Zeilen klassifizieren
3. [ ] Einträge mit MEDIUM-Konfidenz manuell prüfen (47 Stück)
4. [ ] GND-Verknüpfung (Schritt 2) implementieren

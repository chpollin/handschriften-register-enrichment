#!/usr/bin/env python3
"""
Klassifikation von Registereinträgen aus Handschriftenkatalogen
===============================================================

Dieses Skript verwendet Claude Haiku 4.5 für die semantische Klassifikation.
Python übernimmt nur die Infrastruktur (Datei-IO, API-Calls, Parsing).

Kategorien:
- PER: Personen
- GEO: Orte/Geographica
- SOZ: Institutionen/Sozietäten
- SBG: Sachbegriffe
- TIT: Titel/Werke
"""

import pandas as pd
import json
import time
from pathlib import Path

# =============================================================================
# KONFIGURATION
# =============================================================================

# API-Key hier eintragen:
ANTHROPIC_API_KEY = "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"

# Modell: Claude Haiku 4.5
MODEL = "claude-haiku-4-5-20251001"

# Dateien
INPUT_FILE = "M_SB_Kat_5_8_KRZ_Schritt_1.xlsx"
OUTPUT_CSV = "schritt1_klassifiziert.csv"
OUTPUT_XLSX = "schritt1_klassifiziert.xlsx"

# Chunk-Größe (Zeilen pro API-Call)
CHUNK_SIZE = 50

# =============================================================================
# SYSTEM-PROMPT FÜR KLASSIFIKATION
# =============================================================================

SYSTEM_PROMPT = """Du bist ein Experte für historische Handschriftenkataloge und Named Entity Recognition.

Deine Aufgabe: Klassifiziere jeden Registereintrag in eine der folgenden Kategorien:

KATEGORIEN:
- PER = Person (Autoren, Schreiber, Besitzer, historische Personen, Heilige)
- GEO = Geographicum/Ort (Städte, Regionen, Länder)
- SOZ = Sozietät/Institution (Klöster, Orden, Vereine, Bibliotheken)
- SBG = Sachbegriff (Buchschmuck, Datierung, Schreibsprachen, Einband, Format etc.)
- TIT = Titel/Werk (Bücher, Texte, Lieder, Chroniken, Legenden)

WICHTIGE REGELN:

1. KOMBINIERTE EINTRÄGE AUFTRENNEN:
   Wenn ein Eintrag "Ort, Institution" kombiniert (z.B. "München, Franziskaner"),
   gib BEIDE Kategorien zurück:
   - Kategorie_1: GEO, Wert_1: München
   - Kategorie_2: SOZ, Wert_2: Franziskanerkloster München

2. WERTE VOLLSTÄNDIG ÜBERNEHMEN:
   Bei Personen mit Zusatzinfo den VOLLSTÄNDIGEN Namen übernehmen:
   - "Pailler, Bibliothekar in Regensburg" → PER: "Pailler, Bibliothekar in Regensburg"
   - "Henricus, Frater in Heidingsfeld" → PER: "Henricus, Frater in Heidingsfeld"

3. UNTERLEMMA BEACHTEN:
   Manchmal steht die Institution im Unterlemma, nicht im Lemmabegriff:
   - Lemma: "München", Unterlemma: "Franziskaner"
   → GEO: München + SOZ: Franziskanerkloster München

4. MEHRDEUTIGE FÄLLE:
   Bei Unsicherheit wähle die wahrscheinlichste Kategorie und setze Konfidenz auf MEDIUM.

OUTPUT-FORMAT (strikt JSON):
Gib für jede Zeile ein JSON-Objekt zurück, eines pro Zeile:
{"zeile": 1, "kategorie_1": "PER", "wert_1": "Name", "kategorie_2": "", "wert_2": "", "konfidenz": "HIGH"}

Konfidenz-Werte: HIGH, MEDIUM, LOW"""

# =============================================================================
# API-FUNKTIONEN
# =============================================================================

def call_claude_api(prompt, system_prompt=SYSTEM_PROMPT):
    """
    Ruft die Claude API auf.

    Verwendet das anthropic-Paket falls installiert,
    sonst requests für direkten HTTP-Call.
    """
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

        message = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=system_prompt,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return message.content[0].text

    except ImportError:
        # Fallback: Direkter HTTP-Request
        import requests

        headers = {
            "x-api-key": ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }

        data = {
            "model": MODEL,
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }

        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers=headers,
            json=data
        )

        if response.status_code != 200:
            raise Exception(f"API-Fehler: {response.status_code} - {response.text}")

        return response.json()["content"][0]["text"]

def erstelle_chunk_prompt(df_chunk):
    """
    Erstellt den Prompt für einen Chunk von Zeilen.
    """
    prompt = "Klassifiziere die folgenden Registereinträge:\n\n"

    for idx, row in df_chunk.iterrows():
        lemma = row.get('Lemmabegriff', '')
        unterlemma1 = row.get('Unterlemma 1', '')
        unterlemma2 = row.get('Unterlemma 2', '')

        prompt += f"Zeile {idx + 1}: Lemma=\"{lemma}\""
        if pd.notna(unterlemma1) and str(unterlemma1).strip():
            prompt += f", Unterlemma1=\"{unterlemma1}\""
        if pd.notna(unterlemma2) and str(unterlemma2).strip():
            prompt += f", Unterlemma2=\"{unterlemma2}\""
        prompt += "\n"

    prompt += "\nAntworte mit einem JSON-Objekt pro Zeile, jedes auf einer eigenen Zeile."
    return prompt

def parse_api_response(response_text, expected_count):
    """
    Parst die API-Antwort und extrahiert die Klassifikationen.
    """
    ergebnisse = []

    # Versuche JSON-Objekte zu extrahieren
    lines = response_text.strip().split('\n')

    for line in lines:
        line = line.strip()
        if not line or not line.startswith('{'):
            continue

        try:
            obj = json.loads(line)
            ergebnisse.append({
                'Kategorie_1': obj.get('kategorie_1', ''),
                'Wert_1': obj.get('wert_1', ''),
                'Kategorie_2': obj.get('kategorie_2', ''),
                'Wert_2': obj.get('wert_2', ''),
                'Konfidenz': obj.get('konfidenz', 'MEDIUM')
            })
        except json.JSONDecodeError:
            # Versuche JSON aus der Zeile zu extrahieren
            import re
            match = re.search(r'\{[^}]+\}', line)
            if match:
                try:
                    obj = json.loads(match.group())
                    ergebnisse.append({
                        'Kategorie_1': obj.get('kategorie_1', ''),
                        'Wert_1': obj.get('wert_1', ''),
                        'Kategorie_2': obj.get('kategorie_2', ''),
                        'Wert_2': obj.get('wert_2', ''),
                        'Konfidenz': obj.get('konfidenz', 'MEDIUM')
                    })
                except:
                    pass

    # Falls weniger Ergebnisse als erwartet, fülle mit Platzhaltern
    while len(ergebnisse) < expected_count:
        ergebnisse.append({
            'Kategorie_1': 'FEHLER',
            'Wert_1': 'API-Parsing fehlgeschlagen',
            'Kategorie_2': '',
            'Wert_2': '',
            'Konfidenz': 'LOW'
        })

    return ergebnisse[:expected_count]

# =============================================================================
# HAUPTVERARBEITUNG
# =============================================================================

def verarbeite_katalog(input_path, output_csv, output_xlsx):
    """
    Verarbeitet einen Katalog: XLSX einlesen, per API klassifizieren, speichern.
    """
    print(f"Lade Datei: {input_path}")
    df = pd.read_excel(input_path)
    print(f"  -> {len(df)} Zeilen geladen")

    # Prüfe API-Key
    if ANTHROPIC_API_KEY == "HIER_API_KEY_EINTRAGEN":
        print("\n❌ FEHLER: Bitte API-Key in der Datei eintragen!")
        print("   Öffne klassifikation.py und setze ANTHROPIC_API_KEY")
        return None

    # Verarbeite in Chunks
    alle_ergebnisse = []
    total_chunks = (len(df) + CHUNK_SIZE - 1) // CHUNK_SIZE

    print(f"\nVerarbeite {len(df)} Zeilen in {total_chunks} Chunks à {CHUNK_SIZE} Zeilen...")
    print("=" * 60)

    for chunk_idx in range(total_chunks):
        start_idx = chunk_idx * CHUNK_SIZE
        end_idx = min(start_idx + CHUNK_SIZE, len(df))
        df_chunk = df.iloc[start_idx:end_idx]

        print(f"\nChunk {chunk_idx + 1}/{total_chunks} (Zeilen {start_idx + 1}-{end_idx})...")

        # Erstelle Prompt
        prompt = erstelle_chunk_prompt(df_chunk)

        # API-Call
        try:
            response = call_claude_api(prompt)
            ergebnisse = parse_api_response(response, len(df_chunk))
            alle_ergebnisse.extend(ergebnisse)
            print(f"  OK: {len(ergebnisse)} Eintraege klassifiziert")

        except Exception as e:
            error_msg = str(e).encode('ascii', 'replace').decode('ascii')
            print(f"  FEHLER: {error_msg}")
            # Fülle mit Fehlern
            for _ in range(len(df_chunk)):
                alle_ergebnisse.append({
                    'Kategorie_1': 'FEHLER',
                    'Wert_1': error_msg[:100],
                    'Kategorie_2': '',
                    'Wert_2': '',
                    'Konfidenz': 'LOW'
                })

        # Rate-Limiting: Kurze Pause zwischen Chunks
        if chunk_idx < total_chunks - 1:
            time.sleep(1)

    # Füge Klassifikationsspalten hinzu
    df_result = df.copy()
    df_result['Kategorie_1'] = [e['Kategorie_1'] for e in alle_ergebnisse]
    df_result['Wert_1'] = [e['Wert_1'] for e in alle_ergebnisse]
    df_result['Kategorie_2'] = [e['Kategorie_2'] for e in alle_ergebnisse]
    df_result['Wert_2'] = [e['Wert_2'] for e in alle_ergebnisse]
    df_result['Konfidenz'] = [e['Konfidenz'] for e in alle_ergebnisse]

    # Statistik
    print("\n" + "=" * 60)
    print("KLASSIFIKATIONS-STATISTIK")
    print("=" * 60)

    stats = df_result['Kategorie_1'].value_counts()
    for kat, count in stats.items():
        prozent = count / len(df_result) * 100
        print(f"  {kat:10s}: {count:5d} ({prozent:5.1f}%)")

    print("\nKonfidenz-Verteilung:")
    konfidenz_stats = df_result['Konfidenz'].value_counts()
    for konf, count in konfidenz_stats.items():
        prozent = count / len(df_result) * 100
        print(f"  {konf:10s}: {count:5d} ({prozent:5.1f}%)")

    # Speichern
    print(f"\nSpeichere Ergebnisse...")
    df_result.to_csv(output_csv, index=False, encoding='utf-8')
    print(f"  -> CSV: {output_csv}")

    df_result.to_excel(output_xlsx, index=False)
    print(f"  -> XLSX: {output_xlsx}")

    return df_result

# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    work_dir = Path(__file__).parent

    input_path = work_dir / INPUT_FILE
    output_csv = work_dir / OUTPUT_CSV
    output_xlsx = work_dir / OUTPUT_XLSX

    if not input_path.exists():
        print(f"FEHLER: Eingabedatei nicht gefunden: {input_path}")
        exit(1)

    print("=" * 60)
    print("REGISTERKLASSIFIKATION MIT CLAUDE HAIKU 4.5")
    print("=" * 60)

    df_result = verarbeite_katalog(input_path, output_csv, output_xlsx)

    if df_result is not None:
        print("\n" + "=" * 60)
        print("FERTIG!")
        print("=" * 60)

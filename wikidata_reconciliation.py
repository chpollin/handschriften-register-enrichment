#!/usr/bin/env python3
"""
Wikidata Reconciliation für klassifizierte Registereinträge
============================================================

Dieses Skript verknüpft die klassifizierten Einträge mit Wikidata-IDs.
Es verwendet die Wikidata API für die Suche und Claude Haiku 4.5 für
die Validierung (nur bei 100% Sicherheit wird eine ID eingetragen).

Kategorien und ihre Wikidata-Typen (verifiziert):
- PER → Q5 (human), Q13127686 (mythical character)
- GEO → Q515 (city), Q486972 (human settlement)
- SOZ → Q44613 (monastery), Q116214645 (Benedictine monastery)
- TIT → Q7725634 (literary work), Q37484 (epic poem), Q185363 (chronicle), Q208628 (hagiography)
"""

import pandas as pd
import requests
import json
import time
from pathlib import Path

# =============================================================================
# KONFIGURATION
# =============================================================================

ANTHROPIC_API_KEY = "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"
MODEL = "claude-haiku-4-5-20251001"

INPUT_FILE = "schritt1_klassifiziert.csv"
OUTPUT_CSV = "schritt1_mit_wikidata.csv"
OUTPUT_XLSX = "schritt1_mit_wikidata.xlsx"

# Chunk-Größe für LLM-Validierung
CHUNK_SIZE = 30

# Wikidata API Endpunkt
WIKIDATA_API = "https://www.wikidata.org/w/api.php"

# =============================================================================
# WIKIDATA SUCHE
# =============================================================================

def suche_wikidata(suchbegriff, kategorie, sprache="de"):
    """
    Sucht in Wikidata nach einem Begriff und gibt Kandidaten zurück.
    """
    if not suchbegriff or pd.isna(suchbegriff):
        return []

    # Typ-Filter basierend auf Kategorie (verifizierte Q-Nummern)
    # Diese werden im LLM-Prompt zur Validierung verwendet
    type_filter = {
        "PER": ["Q5", "Q13127686"],           # human, mythical character
        "GEO": ["Q515", "Q486972"],           # city, human settlement
        "SOZ": ["Q44613", "Q116214645"],      # monastery, Benedictine monastery
        "TIT": ["Q7725634", "Q37484", "Q185363", "Q208628"],  # literary work, epic, chronicle, hagiography
        "SBG": None                            # Sachbegriffe nicht verknüpfen
    }

    if kategorie == "SBG":
        return []  # Sachbegriffe werden nicht mit Wikidata verknüpft

    params = {
        "action": "wbsearchentities",
        "search": suchbegriff,
        "language": sprache,
        "format": "json",
        "limit": 5,
        "type": "item"
    }

    # Wikidata erfordert einen User-Agent Header
    headers = {
        "User-Agent": "HandschriftenportalReconciliation/1.0 (https://handschriftenportal.de; kontakt@example.de)"
    }

    try:
        response = requests.get(WIKIDATA_API, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()

        kandidaten = []
        for result in data.get("search", []):
            kandidaten.append({
                "id": result.get("id"),
                "label": result.get("label"),
                "description": result.get("description", ""),
                "url": f"https://www.wikidata.org/wiki/{result.get('id')}"
            })

        return kandidaten

    except Exception as e:
        print(f"    Wikidata-Fehler: {e}")
        return []


def hole_wikidata_details(qid):
    """
    Holt detaillierte Informationen zu einer Wikidata-Entität.
    """
    params = {
        "action": "wbgetentities",
        "ids": qid,
        "languages": "de|en",
        "props": "labels|descriptions|claims",
        "format": "json"
    }

    headers = {
        "User-Agent": "HandschriftenportalReconciliation/1.0 (https://handschriftenportal.de; kontakt@example.de)"
    }

    try:
        response = requests.get(WIKIDATA_API, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()

        entity = data.get("entities", {}).get(qid, {})

        # Label extrahieren
        labels = entity.get("labels", {})
        label = labels.get("de", {}).get("value") or labels.get("en", {}).get("value", "")

        # Beschreibung extrahieren
        descriptions = entity.get("descriptions", {})
        description = descriptions.get("de", {}).get("value") or descriptions.get("en", {}).get("value", "")

        # Instance-of (P31) prüfen
        claims = entity.get("claims", {})
        instance_of = []
        for claim in claims.get("P31", []):
            mainsnak = claim.get("mainsnak", {})
            datavalue = mainsnak.get("datavalue", {})
            if datavalue.get("type") == "wikibase-entityid":
                instance_of.append(datavalue.get("value", {}).get("id"))

        return {
            "label": label,
            "description": description,
            "instance_of": instance_of
        }

    except Exception:
        return None


# =============================================================================
# LLM VALIDIERUNG
# =============================================================================

def call_claude_api(prompt):
    """Ruft Claude API auf."""
    import anthropic
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    message = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}]
    )
    return message.content[0].text


def validiere_wikidata_match(eintraege_mit_kandidaten):
    """
    Lässt Claude prüfen, ob die Wikidata-Kandidaten korrekt sind.
    Nur bei 100% Sicherheit wird die ID zurückgegeben.
    """
    if not eintraege_mit_kandidaten:
        return []

    prompt = """Du bist ein Experte für historische Handschriften und Wikidata.

Prüfe für jeden Eintrag, ob der Wikidata-Kandidat EXAKT zur gesuchten Entität passt.

WICHTIGE REGELN:
1. Nur bei 100% SICHERHEIT die Wikidata-ID bestätigen
2. Bei JEDER Unsicherheit: leere ID zurückgeben
3. Historischer Kontext beachten (mittelalterliche Handschriften, deutsche Geschichte)
4. Bei Personen: Lebensdaten und Tätigkeit prüfen
5. Bei Orten: Region/Land prüfen (meist Deutschland/Bayern)
6. Bei Werken: Entstehungszeit und Sprache prüfen (mittelhochdeutsch)
7. Bei mehrdeutigen Namen (z.B. "Heinrich") IMMER leer lassen

ERWARTETE WIKIDATA-TYPEN (instance of):
- PER: Q5 (human) oder Q13127686 (mythical character)
- GEO: Q515 (city) oder Q486972 (human settlement)
- SOZ: Q44613 (monastery) oder Q116214645 (Benedictine monastery)
- TIT: Q7725634 (literary work), Q37484 (epic poem), Q185363 (chronicle), Q208628 (hagiography)

Einträge zu prüfen:
"""

    for i, eintrag in enumerate(eintraege_mit_kandidaten):
        prompt += f"\n{i+1}. Suche: \"{eintrag['wert']}\" (Kategorie: {eintrag['kategorie']})\n"
        prompt += f"   Kontext: {eintrag.get('kontext', 'keiner')}\n"

        if eintrag['kandidaten']:
            prompt += "   Wikidata-Kandidaten:\n"
            for k in eintrag['kandidaten'][:3]:
                prompt += f"   - {k['id']}: {k['label']} - {k['description']}\n"
        else:
            prompt += "   Keine Kandidaten gefunden\n"

    prompt += """
Antworte mit JSON, eine Zeile pro Eintrag:
{"zeile": 1, "wikidata_id": "Q12345", "sicherheit": "100%"}
oder bei Unsicherheit:
{"zeile": 1, "wikidata_id": "", "sicherheit": "unsicher"}

NUR bei absoluter Sicherheit eine ID eintragen!"""

    try:
        response = call_claude_api(prompt)

        # Parse JSON-Antworten
        ergebnisse = []
        for line in response.strip().split('\n'):
            line = line.strip()
            if line.startswith('{'):
                try:
                    obj = json.loads(line)
                    wikidata_id = obj.get('wikidata_id', '')
                    sicherheit = obj.get('sicherheit', '')

                    # Nur bei explizit 100% Sicherheit die ID übernehmen
                    if '100' in str(sicherheit) and wikidata_id:
                        ergebnisse.append(wikidata_id)
                    else:
                        ergebnisse.append('')
                except json.JSONDecodeError:
                    ergebnisse.append('')

        # Auffüllen falls weniger Ergebnisse als Einträge
        while len(ergebnisse) < len(eintraege_mit_kandidaten):
            ergebnisse.append('')

        return ergebnisse[:len(eintraege_mit_kandidaten)]

    except Exception as e:
        print(f"    LLM-Fehler: {e}")
        return ['' for _ in eintraege_mit_kandidaten]


# =============================================================================
# HAUPTVERARBEITUNG
# =============================================================================

def verarbeite_reconciliation(input_path, output_csv, output_xlsx):
    """
    Führt Wikidata-Reconciliation durch.
    """
    print(f"Lade Datei: {input_path}")
    df = pd.read_csv(input_path)
    print(f"  -> {len(df)} Zeilen geladen")

    # Neue Spalte für Wikidata-ID
    df['Wikidata_ID'] = ''

    # Nur Einträge mit Kategorie != SBG verarbeiten
    zu_verarbeiten = df[df['Kategorie_1'].isin(['PER', 'GEO', 'SOZ', 'TIT'])].copy()
    print(f"  -> {len(zu_verarbeiten)} Einträge für Reconciliation (ohne SBG)")

    # TESTMODUS: Nur erste 30 Einträge
    TEST_MODUS = True
    if TEST_MODUS:
        zu_verarbeiten = zu_verarbeiten.head(30)
        print(f"  -> TESTMODUS: Nur {len(zu_verarbeiten)} Einträge")

    # In Chunks verarbeiten
    total_chunks = (len(zu_verarbeiten) + CHUNK_SIZE - 1) // CHUNK_SIZE

    print(f"\nVerarbeite in {total_chunks} Chunks...")
    print("=" * 60)

    verarbeitete = 0
    gefundene = 0

    for chunk_idx in range(total_chunks):
        start_idx = chunk_idx * CHUNK_SIZE
        end_idx = min(start_idx + CHUNK_SIZE, len(zu_verarbeiten))
        chunk_indices = zu_verarbeiten.index[start_idx:end_idx]

        print(f"\nChunk {chunk_idx + 1}/{total_chunks}...")

        # Schritt 1: Wikidata-Kandidaten suchen
        eintraege_mit_kandidaten = []

        for idx in chunk_indices:
            row = df.loc[idx]
            wert = row['Wert_1']
            kategorie = row['Kategorie_1']
            lemmabegriff = row.get('Lemmabegriff', '')

            # Wikidata-Suche
            kandidaten = suche_wikidata(wert, kategorie)

            eintraege_mit_kandidaten.append({
                'idx': idx,
                'wert': wert,
                'kategorie': kategorie,
                'kontext': lemmabegriff,
                'kandidaten': kandidaten
            })

            time.sleep(0.1)  # Rate-Limiting für Wikidata API

        # Schritt 2: LLM-Validierung
        wikidata_ids = validiere_wikidata_match(eintraege_mit_kandidaten)

        # Schritt 3: IDs eintragen
        for eintrag, wikidata_id in zip(eintraege_mit_kandidaten, wikidata_ids):
            if wikidata_id:
                df.at[eintrag['idx'], 'Wikidata_ID'] = wikidata_id
                gefundene += 1

        verarbeitete += len(chunk_indices)
        print(f"  -> {len([w for w in wikidata_ids if w])}/{len(wikidata_ids)} IDs gefunden")

        time.sleep(1)  # Pause zwischen Chunks

    # Statistik
    print("\n" + "=" * 60)
    print("RECONCILIATION-STATISTIK")
    print("=" * 60)

    print(f"\nVerarbeitet: {verarbeitete} Einträge")
    print(f"Wikidata-IDs gefunden: {gefundene} ({gefundene/verarbeitete*100:.1f}%)")

    # Nach Kategorie
    for kat in ['PER', 'GEO', 'SOZ', 'TIT']:
        kat_df = df[df['Kategorie_1'] == kat]
        mit_id = len(kat_df[kat_df['Wikidata_ID'] != ''])
        print(f"  {kat}: {mit_id}/{len(kat_df)} mit Wikidata-ID")

    # Speichern
    print(f"\nSpeichere Ergebnisse...")
    df.to_csv(output_csv, index=False, encoding='utf-8')
    print(f"  -> CSV: {output_csv}")

    df.to_excel(output_xlsx, index=False)
    print(f"  -> XLSX: {output_xlsx}")

    return df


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
        print("Bitte zuerst klassifikation.py ausführen!")
        exit(1)

    print("=" * 60)
    print("WIKIDATA RECONCILIATION")
    print("=" * 60)

    df_result = verarbeite_reconciliation(input_path, output_csv, output_xlsx)

    print("\n" + "=" * 60)
    print("FERTIG!")
    print("=" * 60)

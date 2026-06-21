import json
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config
from app import parsers

def ingest_nist_800_82():
    raw_path = config.RAW_DATA_DIR / "NIST.SP.800-82r3.pdf"
    processed_path = config.PROCESSED_DATA_DIR / "nist_sp_800_82.json"
    
    if not raw_path.exists():
        print(f"Error: Raw file not found: {raw_path}")
        return
        
    pages = parsers.parse_nist_pdf(raw_path)
    
    # Map to schema
    output_data = []
    for page_elem in pages:
        output_data.append({
            "source_id": "nist_sp_800_82_r3",
            "source_type": "standard",
            "title": "NIST SP 800-82 Rev. 3: Guide to Operational Technology (OT) Security",
            "page": page_elem["page"],
            "text": page_elem["text"],
            "url": "https://doi.org/10.6028/NIST.SP.800-82r3"
        })
        
    with open(processed_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    print(f"Ingested NIST SP 800-82. Saved {len(output_data)} pages to {processed_path.name}")

def ingest_nist_csf():
    raw_path = config.RAW_DATA_DIR / "NIST.CSWP.29.pdf"
    processed_path = config.PROCESSED_DATA_DIR / "nist_csf.json"
    
    if not raw_path.exists():
        print(f"Error: Raw file not found: {raw_path}")
        return
        
    pages = parsers.parse_nist_pdf(raw_path)
    
    output_data = []
    for page_elem in pages:
        output_data.append({
            "source_id": "nist_csf_2_0",
            "source_type": "framework",
            "title": "NIST Cybersecurity Framework (CSF) 2.0",
            "page": page_elem["page"],
            "text": page_elem["text"],
            "url": "https://doi.org/10.6028/NIST.CSWP.29"
        })
        
    with open(processed_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    print(f"Ingested NIST CSF 2.0. Saved {len(output_data)} pages to {processed_path.name}")

def ingest_cisa_advisories():
    advisories_dir = config.RAW_DATA_DIR / "advisories"
    processed_path = config.PROCESSED_DATA_DIR / "cisa_advisories.json"
    
    if not advisories_dir.exists():
        print(f"Error: Advisories directory not found: {advisories_dir}")
        return
        
    advisories = []
    for html_file in advisories_dir.glob("*.html"):
        advisory_data = parsers.parse_cisa_html(html_file)
        advisories.append(advisory_data)
        
    with open(processed_path, 'w', encoding='utf-8') as f:
        json.dump(advisories, f, indent=2, ensure_ascii=False)
    print(f"Ingested CISA Advisories. Saved {len(advisories)} advisories to {processed_path.name}")

def ingest_mitre_attack():
    raw_path = config.RAW_DATA_DIR / "ics-attack-v19.1.xlsx"
    processed_path = config.PROCESSED_DATA_DIR / "mitre_attack_ics.json"
    
    if not raw_path.exists():
        print(f"Error: Raw file not found: {raw_path}")
        return
        
    techniques = parsers.parse_mitre_excel(raw_path)
    
    output_data = []
    for tech in techniques:
        # Flatten mitigations list into a nice text block for retrieval/chunking later
        mitigations_text = ""
        if tech["mitigations"]:
            m_parts = []
            for m in tech["mitigations"]:
                m_parts.append(f"- {m['name']}: {m['description']}")
            mitigations_text = "\n".join(m_parts)
            
        output_data.append({
            "source_id": "mitre_attack_ics",
            "source_type": "attack_ics",
            "title": "MITRE ATT&CK for ICS",
            "technique_id": tech["technique_id"],
            "technique_name": tech["technique_name"],
            "description": tech["description"],
            "tactics": tech["tactics"],
            "mitigations": mitigations_text,
            "url": f"https://attack.mitre.org/techniques/{tech['technique_id']}"
        })
        
    with open(processed_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    print(f"Ingested MITRE ATT&CK. Saved {len(output_data)} techniques to {processed_path.name}")

def main():
    print("Starting ingestion pipeline...")
    ingest_nist_800_82()
    ingest_nist_csf()
    ingest_cisa_advisories()
    ingest_mitre_attack()
    print("Ingestion pipeline complete.")

if __name__ == "__main__":
    main()

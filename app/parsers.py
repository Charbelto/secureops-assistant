import json
import re
from datetime import datetime
from pathlib import Path
from bs4 import BeautifulSoup
from pypdf import PdfReader

_MONTHS = (
    "January|February|March|April|May|June|July|August|September|"
    "October|November|December"
)


def cvss31_base_score(vector: str) -> float | None:
    """Compute a CVSS v3.1 base score from its vector string.

    CISA advisory pages expose the CVSS vector (e.g.
    ``CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H``) but not the numeric score,
    so we compute it with the official FIRST formula. Returns None on a malformed
    or non-3.x vector.
    """
    import math

    parts = dict(
        p.split(":", 1) for p in vector.split("/") if ":" in p and not p.startswith("CVSS")
    )
    try:
        av = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}[parts["AV"]]
        ac = {"L": 0.77, "H": 0.44}[parts["AC"]]
        ui = {"N": 0.85, "R": 0.62}[parts["UI"]]
        scope_changed = parts["S"] == "C"
        pr_table = (
            {"N": 0.85, "L": 0.68, "H": 0.5}
            if scope_changed
            else {"N": 0.85, "L": 0.62, "H": 0.27}
        )
        pr = pr_table[parts["PR"]]
        impact_w = {"H": 0.56, "L": 0.22, "N": 0.0}
        conf, integ, avail = impact_w[parts["C"]], impact_w[parts["I"]], impact_w[parts["A"]]
    except KeyError:
        return None

    iss = 1 - (1 - conf) * (1 - integ) * (1 - avail)
    if scope_changed:
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
    else:
        impact = 6.42 * iss
    if impact <= 0:
        return 0.0

    exploitability = 8.22 * av * ac * pr * ui
    raw = (1.08 if scope_changed else 1.0) * (impact + exploitability)
    base = min(raw, 10.0)
    # Official "roundup" to one decimal place.
    return math.ceil(base * 10) / 10


def _normalise_date(raw: str) -> str | None:
    """Convert a raw date string to ISO YYYY-MM-DD, or None if unparseable."""
    raw = raw.strip()
    for fmt in ("%B %d, %Y", "%Y-%m-%d", "%b %d, %Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _extract_published_date(text_content: str) -> str:
    """Extract and ISO-normalise a CISA advisory release date.

    Handles both the modern label-on-its-own-line layout and the older inline
    "Release Date: <value>" layout. Returns "Unknown" if no date is found.
    """
    lines = [ln.strip() for ln in text_content.split("\n")]
    label_re = re.compile(r"^(?:initial\s+|original\s+)?release date:?$", re.IGNORECASE)
    for i, line in enumerate(lines):
        if label_re.match(line):
            for nxt in lines[i + 1 : i + 4]:
                if nxt:
                    iso = _normalise_date(nxt)
                    if iso:
                        return iso
                    break

    # Inline fallback: "Release Date: September 21, 2023" / "Published: 2023-09-21".
    inline = re.search(
        rf"(?:Release Date|Published):\s*((?:{_MONTHS})\s+\d{{1,2}},\s*\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})",
        text_content, re.IGNORECASE,
    )
    if inline:
        return _normalise_date(inline.group(1)) or "Unknown"
    return "Unknown"

def parse_nist_pdf(file_path: Path) -> list:
    """Extract text page-by-page from a NIST PDF standard."""
    print(f"Parsing PDF: {file_path.name}")
    pages_data = []
    
    try:
        reader = PdfReader(file_path)
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                pages_data.append({
                    "page": i + 1,
                    "text": text.strip()
                })
    except Exception as e:
        print(f"Error parsing PDF {file_path}: {e}")
        
    return pages_data

def parse_cisa_html(file_path: Path) -> dict:
    """Parse CISA ICS Advisory HTML file and extract structured metadata."""
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        soup = BeautifulSoup(f.read(), 'html.parser')
        
    # Get title
    title_elem = soup.find('h1') or soup.find('title')
    title = title_elem.text.strip() if title_elem else file_path.stem
    
    # Clean text content
    content_div = soup.find('div', class_='field--name-body') or soup.find('main') or soup
    # Remove script and style elements
    for script in content_div(["script", "style"]):
        script.extract()
    text_content = content_div.get_text(separator="\n")
    
    # Extract CVEs
    cves = list(set(re.findall(r'CVE-\d{4}-\d{4,7}', text_content)))
    
    # Extract CVSS Score and Severity.
    # Try several phrasings used across CISA advisory eras; fall back to None
    # rather than a broad keyword match (the word "Critical" appears in
    # "Critical Infrastructure" on every page and must not drive severity).
    cvss_score = None
    # Preferred: compute from the CVSS v3.1 vector string (present on modern pages).
    vectors = re.findall(r'CVSS:3\.\d/[A-Z:/]+', text_content)
    vector_scores = [s for s in (cvss31_base_score(v) for v in vectors) if s is not None]
    if vector_scores:
        cvss_score = max(vector_scores)
    else:
        # Fallback: numeric score stated in prose (older advisory format).
        cvss_patterns = [
            r'base score of (\d+\.\d+)',
            r'CVSS\s*v?4[^0-9]{0,40}?(\d+\.\d+)',
            r'CVSS\s*v?3[^0-9]{0,40}?(\d+\.\d+)',
        ]
        for pat in cvss_patterns:
            scores = [float(s) for s in re.findall(pat, text_content, re.IGNORECASE)]
            if scores:
                cvss_score = max(scores)
                break

    severity = "Unknown"
    if cvss_score is not None:
        if cvss_score >= 9.0:
            severity = "Critical"
        elif cvss_score >= 7.0:
            severity = "High"
        elif cvss_score >= 4.0:
            severity = "Medium"
        else:
            severity = "Low"
    else:
        # Only trust an explicit "CVSS ... Critical/High/..." severity label,
        # not a bare keyword anywhere in the page.
        sev_match = re.search(
            r'(?:severity|cvss)[^\n]{0,40}\b(Critical|High|Medium|Low)\b',
            text_content, re.IGNORECASE,
        )
        if sev_match:
            severity = sev_match.group(1).capitalize()
                
    # Extract Vendor and Product
    # Common ICS Vendors
    vendors_list = ["Siemens", "Rockwell", "Schneider Electric", "Schneider", "Mitsubishi", "ABB", "Yokogawa", "Honeywell", "GE", "Emerson", "Delta Electronics", "CyberPower", "Zebra", "MachineSense", "Subnet Solutions"]
    detected_vendor = "Unknown"
    for v in vendors_list:
        if re.search(rf'\b{v}\b', title, re.IGNORECASE):
            detected_vendor = v
            break
            
    if detected_vendor == "Unknown":
        for v in vendors_list:
            if re.search(rf'\b{v}\b', text_content[:1000], re.IGNORECASE):
                detected_vendor = v
                break
                
    # Standardize Schneider name
    if "Schneider" in detected_vendor:
        detected_vendor = "Schneider Electric"
        
    # Extracted Date.
    # Current CISA pages render the label and value on separate lines, e.g.
    #   "Release Date" \n "June 18, 2026"   or   "Initial Release Date:" \n "2026-06-18".
    # Older pages used inline "Release Date: September 21, 2023". Handle both and
    # normalise to ISO YYYY-MM-DD so date filtering/sorting works.
    published_date = _extract_published_date(text_content)
    
    # Advisory ID (usually in title/filename like ICSA-24-123-01)
    adv_id_match = re.search(r'ICSA-\d{2}-\d{3}-\d{2}[A-Z]?', title + " " + file_path.name, re.IGNORECASE)
    advisory_id = adv_id_match.group(0).upper() if adv_id_match else file_path.stem.upper()
    
    # Extract Mitigations section
    mitigations_text = "See advisory details."
    # Look for a section header like "5. MITIGATIONS" or "Mitigations"
    mitigation_headers = ["mitigations", "mitigation", "workarounds", "recommendations"]
    lines = text_content.split('\n')
    miti_start = -1
    for i, line in enumerate(lines):
        if any(h in line.lower() for h in mitigation_headers) and len(line.strip()) < 50:
            # check if it looks like a header (e.g. has numbers or is short)
            miti_start = i
            break
            
    if miti_start != -1:
        # Collect next lines until next header or end
        collected = []
        for line in lines[miti_start+1:]:
            # simple header detection for stop
            if re.match(r'^\d+\.\s+[A-Z]', line.strip()) or (line.isupper() and len(line.strip()) > 3 and len(line.strip()) < 30):
                break
            collected.append(line)
        if collected:
            mitigations_text = "\n".join(collected).strip()

    return {
        "source_id": advisory_id,
        "source_type": "advisory",
        "title": title,
        "vendor": detected_vendor,
        "published_date": published_date,
        "severity": severity,
        "cvss_score": cvss_score,
        "cves": cves,
        "content": text_content,
        "mitigations": mitigations_text,
        "url": f"https://www.cisa.gov/news-events/ics-advisories/{file_path.stem}"
    }

def parse_mitre_stix(file_path: Path) -> list:
    """Parse MITRE ATT&CK for ICS STIX 2.0 JSON file."""
    print(f"Parsing MITRE ATT&CK JSON: {file_path.name}")
    techniques = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            stix_data = json.load(f)
            
        objects = stix_data.get("objects", [])
        
        # 1. Parse techniques (attack-pattern)
        tech_dict = {}
        for obj in objects:
            if obj.get("type") == "attack-pattern":
                stix_id = obj.get("id")
                name = obj.get("name")
                description = obj.get("description", "")
                
                # Extract Technique ID (Txxxx)
                tech_id = "Unknown"
                for ref in obj.get("external_references", []):
                    if ref.get("source_name") in ["mitre-attack", "mitre-ics-attack"]:
                        tech_id = ref.get("external_id")
                        break
                        
                # Extract Tactics
                tactics = []
                for phase in obj.get("kill_chain_phases", []):
                    if phase.get("kill_chain_name") == "mitre-ics-attack":
                        tactics.append(phase.get("phase_name").replace("-", " ").title())
                
                tech_dict[stix_id] = {
                    "technique_id": tech_id,
                    "technique_name": name,
                    "description": description,
                    "tactics": tactics,
                    "mitigations": [],
                    "stix_id": stix_id
                }
                
        # 2. Parse course-of-action (mitigations)
        mitigations = {}
        for obj in objects:
            if obj.get("type") == "course-of-action":
                stix_id = obj.get("id")
                name = obj.get("name")
                description = obj.get("description", "")
                mitigations[stix_id] = {
                    "name": name,
                    "description": description
                }
                
        # 3. Parse relationships to link mitigations to techniques
        for obj in objects:
            if obj.get("type") == "relationship" and obj.get("relationship_type") == "mitigates":
                source_ref = obj.get("source_ref")  # course-of-action
                target_ref = obj.get("target_ref")  # attack-pattern
                
                if target_ref in tech_dict and source_ref in mitigations:
                    tech_dict[target_ref]["mitigations"].append(mitigations[source_ref])
                    
        # Convert dictionary to list
        for t_stix_id, t_info in tech_dict.items():
            if t_info["technique_id"] != "Unknown":
                techniques.append(t_info)
                
    except Exception as e:
        print(f"Error parsing MITRE STIX JSON: {e}")
        
    return techniques

def parse_mitre_excel(file_path: Path) -> list:
    """Parse MITRE ATT&CK for ICS Excel file."""
    print(f"Parsing MITRE ATT&CK Excel: {file_path.name}")
    techniques = []
    
    try:
        import pandas as pd
        # Read techniques sheet
        df = pd.read_excel(file_path, sheet_name='techniques')
        df = df.fillna("")
        
        # Read mitigations and relationships
        mitigations_df = pd.read_excel(file_path, sheet_name='mitigations').fillna("")
        rels_df = pd.read_excel(file_path, sheet_name='relationships').fillna("")
        
        # Map mitigation ID to mitigation data
        mitigation_map = {}
        for _, row in mitigations_df.iterrows():
            miti_id = row.get('ID', row.get('STIX ID'))
            mitigation_map[miti_id] = {
                "name": row.get('name', ''),
                "description": row.get('description', '')
            }
            
        # Map technique to its mitigations
        tech_to_mitigations = {}
        for _, row in rels_df.iterrows():
            source = row.get('source ID')
            target = row.get('target ID')
            if source in mitigation_map:
                if target not in tech_to_mitigations:
                    tech_to_mitigations[target] = []
                tech_to_mitigations[target].append(mitigation_map[source])
                
        for _, row in df.iterrows():
            tech_id = row.get('ID', 'Unknown')
            if tech_id == 'Unknown':
                continue
            
            tactics = []
            raw_tactics = row.get('tactics', '')
            if raw_tactics:
                tactics = [t.strip().title() for t in raw_tactics.split(',')]
                
            techniques.append({
                "technique_id": tech_id,
                "technique_name": row.get('name', ''),
                "description": row.get('description', ''),
                "tactics": tactics,
                "mitigations": tech_to_mitigations.get(tech_id, []),
                "url": row.get('url', f"https://attack.mitre.org/techniques/{tech_id}")
            })
            
    except Exception as e:
        print(f"Error parsing MITRE Excel: {e}")
        
    return techniques


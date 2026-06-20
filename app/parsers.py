import json
import re
from pathlib import Path
from bs4 import BeautifulSoup
from pypdf import PdfReader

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
    
    # Extract CVSS Score and Severity
    cvss_match = re.search(r'CVSS v3.*?(\d+\.\d+)', text_content, re.IGNORECASE)
    cvss_score = float(cvss_match.group(1)) if cvss_match else None
    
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
        # Fallback keyword match
        for s in ["Critical", "High", "Medium", "Low"]:
            if re.search(rf'\b{s}\b', text_content, re.IGNORECASE):
                severity = s
                break
                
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
        
    # Extracted Date
    # CISA advisory dates are often written as: "Release Date: September 21, 2023" or "Original Release Date: ..."
    date_match = re.search(r'(?:Release Date|Date|Published):\s*([A-Za-z]+ \d{1,2}, \d{4})', text_content, re.IGNORECASE)
    published_date = date_match.group(1) if date_match else "Unknown"
    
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

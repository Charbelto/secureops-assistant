import re
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config

# Basic character splitter that mimics token counting roughly (4 chars ~ 1 token)
def split_text_recursive(text: str, chunk_size_chars: int = 3200, chunk_overlap_chars: int = 500) -> list:
    """Recursively split text by paragraphs, sentences, and words to avoid cutting sentences in half."""
    separators = ["\n\n", "\n", ". ", " ", ""]
    
    if len(text) <= chunk_size_chars:
        return [text.strip()] if text.strip() else []
        
    for sep in separators:
        if sep == "" or sep in text:
            splits = text.split(sep) if sep else list(text)
            chunks = []
            current_chunk = []
            current_len = 0
            
            for s in splits:
                s_len = len(s) + len(sep) if sep else len(s)
                if current_len + s_len > chunk_size_chars and current_len > 0:
                    joined = sep.join(current_chunk) if sep else "".join(current_chunk)
                    chunks.append(joined.strip())
                    
                    # Compute overlap
                    overlap_len = 0
                    overlap_chunk = []
                    for prev_s in reversed(current_chunk):
                        prev_len = len(prev_s) + len(sep) if sep else len(prev_s)
                        if overlap_len + prev_len > chunk_overlap_chars:
                            break
                        overlap_chunk.insert(0, prev_s)
                        overlap_len += prev_len
                        
                    current_chunk = overlap_chunk + [s]
                    current_len = overlap_len + s_len
                else:
                    current_chunk.append(s)
                    current_len += s_len
                    
            if current_chunk:
                joined = sep.join(current_chunk) if sep else "".join(current_chunk)
                if joined.strip():
                    chunks.append(joined.strip())
                    
            # If the resulting chunks are mostly within the size limit, return them.
            # If a single split is still too large, we should recurse on it, but for simplicity
            # in this hackathon pipeline, this flat loop approach is effective enough.
            # A true recursive approach would call _split on oversized chunks.
            
            # Let's ensure no chunk is wildly over the limit
            if all(len(c) <= chunk_size_chars + max(100, len(sep)) for c in chunks):
                return chunks
                
    # Fallback to naive
    chunks = []
    start = 0
    while start < len(text):
        chunks.append(text[start:start+chunk_size_chars])
        start += chunk_size_chars - chunk_overlap_chars
    return chunks

def detect_nist_section(text: str, current_section: str = "Unknown") -> str:
    """Detect section heading in a block of text."""
    # Look for patterns like "5.4.3 Remote Access" or "Section 5.4"
    lines = text.split('\n')
    for line in lines[:5]:  # Usually at the top of a page
        line = line.strip()
        # Regex for section numbers: e.g., 5.4.3, 10.1, etc.
        match = re.match(r'^(\d+\.\d+(?:\.\d+)*)\s+([A-Z][a-zA-Z\s,\-\(\)]+)$', line)
        if match:
            return f"{match.group(1)} {match.group(2)}"
        
        # Regex for "Section X.X"
        match_sec = re.match(r'^(Section\s+\d+\.?\d*)\b', line, re.IGNORECASE)
        if match_sec:
            return line
            
    return current_section

def chunk_nist_800_82(data: list) -> list:
    """Structure-aware chunking for NIST SP 800-82 Rev 3."""
    chunks = []
    current_section = "Unknown"
    
    # Sort pages by page number just in case
    data = sorted(data, key=lambda x: x["page"])
    
    for page_elem in data:
        page_num = page_elem["page"]
        text = page_elem["text"]
        
        # Update current section if a new one is detected
        current_section = detect_nist_section(text, current_section)
        
        # Split text into overlapping blocks (700-1000 tokens ~ 2800-4000 characters)
        page_chunks = split_text_recursive(text, chunk_size_chars=3200, chunk_overlap_chars=500)
        
        for idx, text_chunk in enumerate(page_chunks):
            # Prepend context to chunk content
            formatted_content = (
                f"Source: NIST SP 800-82 Rev. 3\n"
                f"Section: {current_section}\n"
                f"Page: {page_num}\n"
                f"Content:\n{text_chunk}"
            )
            
            chunk_metadata = {
                "source_id": "nist_sp_800_82_r3",
                "source_type": "standard",
                "title": "NIST SP 800-82 Rev. 3: Guide to Operational Technology (OT) Security",
                "section": current_section,
                "page": page_num,
                "url": page_elem["url"],
                "chunk_index": idx,
                "vendor": "Unknown",
                "severity": "Unknown"
            }
            
            chunks.append({
                "content": formatted_content,
                "metadata": chunk_metadata
            })
            
    return chunks

def chunk_nist_csf(data: list) -> list:
    """Split NIST CSF into smaller category-sized chunks."""
    chunks = []
    current_function = "Unknown"
    
    for page_elem in data:
        page_num = page_elem["page"]
        text = page_elem["text"]
        
        # Look for framework functions: GOVERN (GV), IDENTIFY (ID), PROTECT (PR), DETECT (DE), RESPOND (RS), RECOVER (RC)
        for line in text.split('\n'):
            line = line.strip()
            # If line is exactly a function name or starts with function code
            for func in ["GOVERN", "IDENTIFY", "PROTECT", "DETECT", "RESPOND", "RECOVER"]:
                if func in line.upper() and len(line) < 30:
                    current_function = func
                    break
        
        # CSF 2.0 uses smaller chunks
        page_chunks = split_text_recursive(text, chunk_size_chars=1600, chunk_overlap_chars=200)
        
        for idx, text_chunk in enumerate(page_chunks):
            formatted_content = (
                f"Source: NIST Cybersecurity Framework 2.0\n"
                f"Function: {current_function}\n"
                f"Page: {page_num}\n"
                f"Content:\n{text_chunk}"
            )
            
            chunk_metadata = {
                "source_id": "nist_csf_2_0",
                "source_type": "framework",
                "title": "NIST Cybersecurity Framework (CSF) 2.0",
                "section": current_function,
                "page": page_num,
                "url": page_elem["url"],
                "chunk_index": idx,
                "vendor": "Unknown",
                "severity": "Unknown"
            }
            
            chunks.append({
                "content": formatted_content,
                "metadata": chunk_metadata
            })
            
    return chunks

def chunk_cisa_advisories(data: list) -> list:
    """Field-aware chunking for CISA advisories. Prepend metadata to prevent decoupling."""
    chunks = []
    
    for adv in data:
        adv_id = adv["source_id"]
        title = adv["title"]
        vendor = adv["vendor"]
        severity = adv["severity"]
        published_date = adv["published_date"]
        cves_str = ", ".join(adv["cves"]) if adv["cves"] else "None"
        mitigations = adv["mitigations"]
        content = adv["content"]
        # Surface the computed CVSS base score in the chunk TEXT (not just metadata)
        # so answers to "what is the CVSS score?" are grounded in the context.
        cvss_score = adv.get("cvss_score")
        cvss_str = f"{cvss_score} ({severity})" if cvss_score is not None else f"{severity}"

        # Split full advisory content if very long, but always prepend header metadata
        content_chunks = split_text_recursive(content, chunk_size_chars=2000, chunk_overlap_chars=300)

        # 1. Main Content chunks
        for idx, text_chunk in enumerate(content_chunks):
            formatted_content = (
                f"Source: CISA ICS Advisory {adv_id}\n"
                f"Title: {title}\n"
                f"Vendor: {vendor}\n"
                f"Severity: {severity}\n"
                f"CVSS Base Score: {cvss_str}\n"
                f"Published Date: {published_date}\n"
                f"CVEs: {cves_str}\n"
                f"Content:\n{text_chunk}"
            )
            
            metadata = {
                "source_id": adv_id,
                "source_type": "advisory",
                "title": title,
                "vendor": vendor,
                "published_date": published_date,
                "severity": severity,
                "url": adv["url"],
                "chunk_type": "overview",
                "chunk_index": idx
            }
            chunks.append({
                "content": formatted_content,
                "metadata": metadata
            })
            
        # 2. Mitigations specific chunk (bound to metadata)
        mitigation_content = (
            f"Source: CISA ICS Advisory {adv_id}\n"
            f"Title: {title}\n"
            f"Vendor: {vendor}\n"
            f"Severity: {severity}\n"
            f"Recommended Mitigations:\n{mitigations}"
        )
        miti_metadata = {
            "source_id": adv_id,
            "source_type": "advisory",
            "title": title,
            "vendor": vendor,
            "published_date": published_date,
            "severity": severity,
            "url": adv["url"],
            "chunk_type": "mitigations",
            "chunk_index": len(content_chunks)
        }
        chunks.append({
            "content": mitigation_content,
            "metadata": miti_metadata
        })
        
    return chunks

def chunk_mitre_attack(data: list) -> list:
    """Chunk by technique for MITRE ATT&CK for ICS."""
    chunks = []
    
    for idx, tech in enumerate(data):
        tech_id = tech["technique_id"]
        name = tech["technique_name"]
        desc = tech["description"]
        tactics_str = ", ".join(tech["tactics"])
        mitigations = tech["mitigations"] if tech["mitigations"] else "None documented."
        
        formatted_content = (
            f"Source: MITRE ATT&CK for ICS\n"
            f"Technique: {name} ({tech_id})\n"
            f"Tactics: {tactics_str}\n"
            f"Description:\n{desc}\n"
            f"Mitigations / Countermeasures:\n{mitigations}"
        )
        
        metadata = {
            "source_id": "mitre_attack_ics",
            "source_type": "attack_ics",
            "title": "MITRE ATT&CK for ICS",
            "technique_id": tech_id,
            "technique_name": name,
            "section": tactics_str,
            "url": tech["url"],
            "vendor": "Unknown",
            "severity": "Unknown",
            "chunk_index": idx
        }
        
        chunks.append({
            "content": formatted_content,
            "metadata": metadata
        })
        
    return chunks

def process_and_chunk_all() -> list:
    """Load all processed JSON files and run chunking."""
    all_chunks = []
    
    # 1. NIST SP 800-82
    nist_path = config.PROCESSED_DATA_DIR / "nist_sp_800_82.json"
    if nist_path.exists():
        with open(nist_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        all_chunks.extend(chunk_nist_800_82(data))
        
    # 2. NIST CSF
    csf_path = config.PROCESSED_DATA_DIR / "nist_csf.json"
    if csf_path.exists():
        with open(csf_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        all_chunks.extend(chunk_nist_csf(data))
        
    # 3. CISA Advisories
    cisa_path = config.PROCESSED_DATA_DIR / "cisa_advisories.json"
    if cisa_path.exists():
        with open(cisa_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        all_chunks.extend(chunk_cisa_advisories(data))
        
    # 4. MITRE ATT&CK
    mitre_path = config.PROCESSED_DATA_DIR / "mitre_attack_ics.json"
    if mitre_path.exists():
        with open(mitre_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        all_chunks.extend(chunk_mitre_attack(data))
        
    print(f"Total chunks created: {len(all_chunks)}")
    return all_chunks
import json  # put import here to support independent script run

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import chunking

def test_chunk_nist_800_82():
    dummy_data = [
        {
            "page": 10,
            "text": "5.4.3 Remote Access\nRemote access is an essential component of OT systems. It must be carefully controlled.",
            "url": "https://doi.org/10.6028/NIST.SP.800-82r3"
        }
    ]
    chunks = chunking.chunk_nist_800_82(dummy_data)
    assert len(chunks) > 0
    assert chunks[0]["metadata"]["source_id"] == "nist_sp_800_82_r3"
    assert chunks[0]["metadata"]["source_type"] == "standard"
    assert chunks[0]["metadata"]["page"] == 10
    assert "5.4.3 Remote Access" in chunks[0]["metadata"]["section"]

def test_chunk_nist_csf():
    dummy_data = [
        {
            "page": 2,
            "text": "PROTECT (PR)\nAccess control measures should be implemented to prevent unauthorized access.",
            "url": "https://doi.org/10.6028/NIST.CSWP.29"
        }
    ]
    chunks = chunking.chunk_nist_csf(dummy_data)
    assert len(chunks) > 0
    assert chunks[0]["metadata"]["source_id"] == "nist_csf_2_0"
    assert chunks[0]["metadata"]["source_type"] == "framework"
    assert "PROTECT" in chunks[0]["metadata"]["section"]

def test_chunk_cisa_advisories():
    dummy_advisories = [
        {
            "source_id": "ICSA-24-123-01",
            "title": "Siemens SIMATIC S7-1500 Vulnerability",
            "vendor": "Siemens",
            "severity": "Critical",
            "published_date": "2024-05-02",
            "cves": ["CVE-2024-1234"],
            "content": "A vulnerability exists in the web server of SIMATIC products.",
            "mitigations": "Disable web server or restrict access.",
            "url": "https://www.cisa.gov/news-events/ics-advisories/icsa-24-123-01"
        }
    ]
    chunks = chunking.chunk_cisa_advisories(dummy_advisories)
    # Should create overview chunk + mitigation chunk
    assert len(chunks) >= 2
    
    # Check overview chunk
    overview = chunks[0]
    assert overview["metadata"]["source_id"] == "ICSA-24-123-01"
    assert overview["metadata"]["vendor"] == "Siemens"
    assert overview["metadata"]["severity"] == "Critical"
    assert "CVE-2024-1234" in overview["content"]
    
    # Check mitigations chunk
    miti = chunks[-1]
    assert miti["metadata"]["source_id"] == "ICSA-24-123-01"
    assert miti["metadata"]["vendor"] == "Siemens"
    assert "Disable web server" in miti["content"]

def test_chunk_mitre_attack():
    dummy_techniques = [
        {
            "technique_id": "T0801",
            "technique_name": "Bypass Restrict File Execution",
            "description": "Adversaries may bypass Restrict File Execution controls.",
            "tactics": ["Initial Access"],
            "mitigations": "- Restrict execution: Limit folder rights.",
            "url": "https://attack.mitre.org/techniques/T0801"
        }
    ]
    chunks = chunking.chunk_mitre_attack(dummy_techniques)
    assert len(chunks) == 1
    assert chunks[0]["metadata"]["source_id"] == "mitre_attack_ics"
    assert chunks[0]["metadata"]["technique_id"] == "T0801"
    assert "T0801" in chunks[0]["content"]

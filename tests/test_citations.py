import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import answer

def test_validate_citations():
    mock_context_chunks = [
        {
            "content": "Source: NIST SP 800-82 Rev. 3\nSection: 5.4 Remote Access\nContent: OT systems require controlled remote access.",
            "metadata": {"source_id": "nist_sp_800_82_r3", "source_type": "standard"}
        },
        {
            "content": "Source: CISA ICS Advisory ICSA-24-123-01\nTitle: Siemens SIMATIC S7\nMitigations: Disable web server.",
            "metadata": {"source_id": "ICSA-24-123-01", "source_type": "advisory"}
        }
    ]
    
    # 1. Test case: All citations are valid
    valid_answer = (
        "NIST recommends restricting remote access to OT networks [NIST SP 800-82 Rev. 3, Section 5.4]. "
        "Also, Siemens SIMATIC S7 web server should be disabled [CISA ICS Advisory ICSA-24-123-01]."
    )
    invalid_cites = answer.validate_citations(valid_answer, mock_context_chunks)
    assert len(invalid_cites) == 0
    
    # 2. Test case: Contains an invalid citation (citing a source not in context)
    invalid_answer = (
        "NIST recommends restricting remote access [NIST SP 800-82 Rev. 3, Section 5.4]. "
        "Also, Rockwell Automation PLC web server should be restricted [CISA ICS Advisory ICSA-23-999-99]."
    )
    invalid_cites = answer.validate_citations(invalid_answer, mock_context_chunks)
    assert len(invalid_cites) == 1
    assert "ICSA-23-999-99" in invalid_cites[0]


def test_validate_citations_identifier_hallucinations():
    """The validator must catch invented technique IDs, CVEs, and page numbers."""
    chunks = [
        {
            "content": (
                "Source: NIST SP 800-82 Rev. 3\nSection: 5.4 Remote Access\nPage: 112\n"
                "Content: OT systems require controlled remote access."
            ),
            "metadata": {"source_id": "nist_sp_800_82_r3", "source_type": "standard", "page": 112,
                         "title": "NIST SP 800-82 Rev. 3"},
        },
        {
            "content": (
                "Source: MITRE ATT&CK for ICS\nTechnique: Modify Control Logic (T0833)\n"
                "Description: Adversaries may modify control logic. CVE-2024-1234 referenced."
            ),
            "metadata": {"source_id": "mitre_attack_ics", "source_type": "attack_ics",
                         "technique_id": "T0833", "title": "MITRE ATT&CK for ICS"},
        },
    ]

    # Valid: real technique ID, real page, real CVE.
    good = (
        "Control logic can be modified [MITRE ATT&CK for ICS, T0833]. "
        "Remote access must be controlled [NIST SP 800-82 Rev. 3, p. 112]. "
        "See [CVE-2024-1234]."
    )
    assert answer.validate_citations(good, chunks) == []

    # Invalid: hallucinated technique ID, page, and CVE not in context.
    bad_tech = answer.validate_citations("Logic attack [MITRE ATT&CK for ICS, T9999].", chunks)
    assert any("T9999" in c for c in bad_tech)

    bad_page = answer.validate_citations("Remote access [NIST SP 800-82 Rev. 3, p. 999].", chunks)
    assert any("999" in c for c in bad_page)

    bad_cve = answer.validate_citations("Vulnerability [CVE-2099-9999].", chunks)
    assert any("CVE-2099-9999" in c for c in bad_cve)

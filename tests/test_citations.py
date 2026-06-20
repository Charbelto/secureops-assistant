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

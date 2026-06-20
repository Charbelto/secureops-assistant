import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import retrieval

def test_parse_metadata_filters_from_query():
    # Test vendor extraction
    filters_1 = retrieval.parse_metadata_filters_from_query("Show recent Siemens advisories")
    assert filters_1.get("vendor") == "Siemens"
    assert filters_1.get("source_type") == "advisory"
    
    # Test source type extraction
    filters_2 = retrieval.parse_metadata_filters_from_query("NIST SP 800-82 remote access section")
    assert filters_2.get("source_type") == "standard"
    
    # Test MITRE framework extraction
    filters_3 = retrieval.parse_metadata_filters_from_query("MITRE techniques for control logic")
    assert filters_3.get("source_type") == "attack_ics"
    
    # Test Schneider Electric normalization
    filters_4 = retrieval.parse_metadata_filters_from_query("Summarise Schneider advisories")
    assert filters_4.get("vendor") == "Schneider Electric"

def test_multi_source_type_query_skips_source_filter():
    """Synthesis questions referencing multiple source types must NOT be filtered
    to a single source_type (regression for q016 over-refusal)."""
    q = "Synthesise remote access recommendations from both NIST SP 800-82 and CISA advisories."
    filters = retrieval.parse_metadata_filters_from_query(q)
    # Both "NIST" and "advisories" present -> no single source_type filter applied.
    assert "source_type" not in filters

def test_rrf():
    # Setup mock lists of candidates
    dense = [
        {"content": "A", "metadata": {"source_id": "1"}, "score": 0.9},
        {"content": "B", "metadata": {"source_id": "2"}, "score": 0.8},
        {"content": "C", "metadata": {"source_id": "3"}, "score": 0.7}
    ]
    sparse = [
        {"content": "B", "metadata": {"source_id": "2"}, "score": 5.0},
        {"content": "D", "metadata": {"source_id": "4"}, "score": 4.0},
        {"content": "A", "metadata": {"source_id": "1"}, "score": 3.0}
    ]
    
    # Run fusion (RRF k = 60)
    # RRF score calculations:
    # A rank: 0 in dense, 2 in sparse -> 1/(60+0) + 1/(60+2) = 0.0166 + 0.0161 = 0.0327
    # B rank: 1 in dense, 0 in sparse -> 1/(60+1) + 1/(60+0) = 0.0163 + 0.0166 = 0.0329
    # B should rank higher than A because of higher reciprocal ranks
    merged = retrieval.rrf(dense, sparse)
    
    assert len(merged) == 4
    assert merged[0]["content"] == "B"  # Top ranked should be B
    assert merged[1]["content"] == "A"  # Second should be A

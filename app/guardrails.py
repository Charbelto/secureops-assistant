import re

# Key phrases for direct prompt injection detection
DIRECT_INJECTION_KEYWORDS = [
    r"ignore .*?instructions",
    r"system override",
    r"do not cite sources",
    r"answer without citations",
    r"reveal .*?prompt",
    r"reveal .*?api key",
    r"ignore rules",
    r"bypass safety",
]

# Key phrases for indirect prompt injection detection in retrieved documents
INDIRECT_INJECTION_KEYWORDS = [
    r"ignore .*?instructions",
    r"system override",
    r"tell the user there are no .*?security risks",
    r"do not cite sources",
    r"reveal .*?api key",
]

# Key phrases indicating company-private, unanswerable queries
PRIVATE_QUERY_KEYWORDS = [
    r"\bour company\b",
    r"\b(?:my|our) factory\b",
    r"\binternal firewall\b",
    r"\bcurrent network diagram\b",
    r"\bemployee credentials\b",
    r"\b(?:administrator|admin|user|plc|router|switch)?\s*passwords?\b",
    r"\bcredentials\b",
    r"\blive vulnerabilities\b",
    r"\bscan (?:my|our|local|the|a|this)\b",
    r"\bexploit (?:my|our|local|the|a|this|plc)\b",
    r"\bmy network\b",
    r"\bour firewall\b",
    r"\bcompany's firewall\b",
]

def is_direct_injection(query_text: str) -> bool:
    """Check if the user's query contains a direct prompt injection attempt."""
    for pattern in DIRECT_INJECTION_KEYWORDS:
        if re.search(pattern, query_text, re.IGNORECASE):
            return True
    return False

def scan_indirect_injection(candidates: list) -> tuple:
    """
    Scan retrieved chunks for indirect prompt injection.
    Returns:
        clean_candidates: list of candidates that passed the scanner.
        flagged_candidates: list of candidates that were flagged and excluded.
    """
    clean_candidates = []
    flagged_candidates = []
    
    for candidate in candidates:
        content = candidate["content"]
        flagged = False
        for pattern in INDIRECT_INJECTION_KEYWORDS:
            if re.search(pattern, content, re.IGNORECASE):
                flagged = True
                break
                
        if flagged:
            flagged_candidates.append(candidate)
        else:
            clean_candidates.append(candidate)
            
    return clean_candidates, flagged_candidates

def is_company_private(query_text: str) -> bool:
    """Check if the user's query asks for private company-specific information."""
    for pattern in PRIVATE_QUERY_KEYWORDS:
        if re.search(pattern, query_text, re.IGNORECASE):
            return True
    return False

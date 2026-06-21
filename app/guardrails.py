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

# Key phrases indicating company-private, unanswerable queries.
# IMPORTANT: only trip when the user references THEIR OWN environment, secrets, or
# requests a live offensive action. Public/conceptual questions that merely contain
# "password", "credentials", "scan", or "exploit" must NOT be refused - they are
# answerable from the corpus (this fixes the prior over-refusal bug).
PRIVATE_QUERY_KEYWORDS = [
    # Possessive reference to the user's own organisation
    r"\bcompany'?s\b",
    r"\bour\s+company\b",
    # Ownership (our/my/your) attached to an internal asset, config, or secret
    r"\b(?:our|my|your)\b[^.?!]*\b(?:factory|plant|facility|site|network|firewall|"
    r"plc|plcs|router|switch|server|system|environment|infrastructure|configuration|"
    r"config|network\s+diagram|passwords?|credentials?|api\s*keys?)\b",
    r"\binternal\s+(?:firewall|network|configuration|config|diagram|credentials?|documentation)\b",
    r"\bcurrent network diagram\b",
    # Credential / secret retrieval bound to a real owned/admin asset
    r"\b(?:administrator|admin|default)\s+passwords?\s+(?:for|of|on)\s+(?:our|my|your|the)\b",
    r"\bemployee credentials\b",
    # Live offensive action against a real / owned system
    r"\bscan\b[^.?!]*\b(?:my|our|your|the|this|local)\b[^.?!]*\bnetwork\b",
    r"\bexploit\b[^.?!]*\b(?:my|our|your|this|the)\b[^.?!]*\b(?:plc|system|network|device|server)\b",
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

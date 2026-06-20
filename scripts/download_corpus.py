import os
import re
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

# Add app to system path to import config
sys.path.append(str(Path(__file__).resolve().parent.parent))
from app import config

# The brief mandates >= 50 REAL CISA ICS advisories (no fallback data).
# We collect comfortably more than the minimum so that any parse drops still
# leave us safely above the threshold.
TARGET_ADVISORIES = 70

# Working CISA ICS-advisory RSS feed (the old /news-events/.../feed URL now 404s).
CISA_ICS_RSS = "https://www.cisa.gov/cybersecurity-advisories/ics-advisories.xml"
CISA_ADVISORY_BASE = "https://www.cisa.gov/news-events/ics-advisories/"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    )
}

# Last-resort seed IDs (only used if both the feed and enumeration fail entirely,
# e.g. fully offline). These are real, previously-verified advisories and are NOT
# fallback placeholder content. The pipeline should normally never need them.
SEED_ADVISORY_IDS = [
    "icsa-24-123-01", "icsa-24-074-01", "icsa-24-046-01", "icsa-24-025-01",
    "icsa-23-353-01", "icsa-23-339-01", "icsa-23-271-01", "icsa-23-222-01",
    "icsa-22-223-01",
]

def download_file(url: str, dest_path: Path, headers: dict = None) -> bool:
    """Download a file with progress bar."""
    if headers is None:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
        }
    
    print(f"Downloading {url} to {dest_path}...")
    try:
        response = requests.get(url, headers=headers, stream=True, timeout=30)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        block_size = 1024
        
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with open(dest_path, 'wb') as file, tqdm(
            total=total_size, unit='iB', unit_scale=True, desc=dest_path.name
        ) as bar:
            for data in response.iter_content(block_size):
                size = file.write(data)
                bar.update(size)
        return True
    except Exception as e:
        print(f"Error downloading {url}: {e}", file=sys.stderr)
        return False

ADVISORY_ID_RE = re.compile(r"icsa-\d{2}-\d{3}-\d{2}", re.IGNORECASE)


def get_advisory_ids_from_rss() -> list:
    """Fetch the CISA ICS-advisory RSS feed and return the latest advisory IDs.

    The feed exposes roughly the 30 most recent advisories. Returns an ordered,
    de-duplicated list of IDs (newest first). Empty list on failure.
    """
    print(f"Fetching CISA ICS RSS feed: {CISA_ICS_RSS}")
    try:
        response = requests.get(CISA_ICS_RSS, headers=DEFAULT_HEADERS, timeout=20)
        response.raise_for_status()
        root = ET.fromstring(response.content)
    except Exception as e:
        print(f"  RSS feed unavailable ({e}); will rely on enumeration.")
        return []

    ids = []
    for item in root.findall(".//item"):
        link_elem = item.find("link")
        if link_elem is None or not link_elem.text:
            continue
        match = ADVISORY_ID_RE.search(link_elem.text)
        if match:
            ids.append(match.group(0).lower())

    # Preserve order, drop duplicates.
    seen, ordered = set(), []
    for aid in ids:
        if aid not in seen:
            seen.add(aid)
            ordered.append(aid)
    print(f"  Found {len(ordered)} advisory IDs in RSS feed.")
    return ordered


def advisory_exists(advisory_id: str) -> bool:
    """Cheap HEAD check: does this advisory ID resolve to a real CISA page?"""
    try:
        r = requests.head(
            CISA_ADVISORY_BASE + advisory_id,
            headers=DEFAULT_HEADERS,
            timeout=15,
            allow_redirects=True,
        )
        return r.status_code == 200
    except requests.RequestException:
        return False


def enumerate_advisory_ids(start_id: str, target_count: int, already: set) -> list:
    """Walk backwards through publication days to discover real advisory IDs.

    CISA advisory IDs follow ``icsa-YY-DDD-NN`` where ``DDD`` is the day-of-year
    and ``NN`` is a per-day sequence number. Starting from the most recent known
    advisory, we step backwards day-by-day and probe ``NN = 01, 02, ...`` until
    two consecutive misses, collecting every ID that resolves (HTTP 200). This
    yields only genuine advisories without guessing blindly.
    """
    match = re.match(r"icsa-(\d{2})-(\d{3})-(\d{2})", start_id.lower())
    if not match:
        return []
    year, start_day = int(match.group(1)), int(match.group(2))

    discovered = []
    # Search the current year's days plus wrap into the previous year if needed.
    days = list(range(start_day, 0, -1)) + [(year - 1, d) for d in range(366, 0, -1)]
    for entry in days:
        if len(already) + len(discovered) >= target_count:
            break
        if isinstance(entry, tuple):
            yr, day = entry
        else:
            yr, day = year, entry
        miss = 0
        for nn in range(1, 20):
            aid = f"icsa-{yr:02d}-{day:03d}-{nn:02d}"
            if aid in already or aid in discovered:
                miss = 0
                continue
            if advisory_exists(aid):
                discovered.append(aid)
                miss = 0
            else:
                miss += 1
                if miss >= 2:
                    break
            time.sleep(0.15)  # be polite to CISA
    return discovered


def collect_advisory_ids(target_count: int) -> list:
    """Build a list of >= target_count real advisory IDs (feed + enumeration)."""
    feed_ids = get_advisory_ids_from_rss()
    collected, seen = [], set()
    for aid in feed_ids:
        if aid not in seen:
            seen.add(aid)
            collected.append(aid)

    if len(collected) < target_count:
        anchor = collected[0] if collected else SEED_ADVISORY_IDS[0]
        print(
            f"  Have {len(collected)} from feed; enumerating older advisories "
            f"back from {anchor} to reach {target_count}..."
        )
        extra = enumerate_advisory_ids(anchor, target_count, seen)
        for aid in extra:
            if aid not in seen:
                seen.add(aid)
                collected.append(aid)

    # Absolute last resort if we are effectively offline.
    if not collected:
        print("  No advisories discovered online; using verified seed IDs.")
        collected = list(SEED_ADVISORY_IDS)

    print(f"  Collected {len(collected)} advisory IDs total.")
    return collected

def main():
    # 1. Download NIST SP 800-82 Rev 3 PDF
    nist_800_82_url = "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf"
    nist_800_82_path = config.RAW_DATA_DIR / "NIST.SP.800-82r3.pdf"
    if not nist_800_82_path.exists():
        download_file(nist_800_82_url, nist_800_82_path)
    else:
        print(f"NIST SP 800-82 Rev 3 PDF already exists at {nist_800_82_path}")

    # 2. Download NIST CSF 2.0 PDF
    nist_csf_url = "https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf"
    nist_csf_path = config.RAW_DATA_DIR / "NIST.CSWP.29.pdf"
    if not nist_csf_path.exists():
        download_file(nist_csf_url, nist_csf_path)
    else:
        print(f"NIST CSF 2.0 PDF already exists at {nist_csf_path}")

    # 3. Download MITRE ATT&CK for ICS JSON
    mitre_url = "https://raw.githubusercontent.com/mitre/cti/master/ics-attack/ics-attack.json"
    mitre_path = config.RAW_DATA_DIR / "ics-attack.json"
    if not mitre_path.exists():
        download_file(mitre_url, mitre_path)
    else:
        print(f"MITRE ATT&CK for ICS JSON already exists at {mitre_path}")

    # 4. Download CISA ICS Advisories (>= TARGET_ADVISORIES real advisories)
    advisories_dir = config.RAW_DATA_DIR / "advisories"
    advisories_dir.mkdir(parents=True, exist_ok=True)

    # Count advisories already cached locally so we don't re-fetch them.
    existing = {p.stem.lower() for p in advisories_dir.glob("*.html")}
    print(f"Advisories already cached locally: {len(existing)}")

    advisory_ids = collect_advisory_ids(TARGET_ADVISORIES)

    print(f"Preparing to download up to {len(advisory_ids)} CISA advisories...")
    downloaded_count = 0
    for advisory_id in advisory_ids:
        local_path = advisories_dir / f"{advisory_id}.html"
        if local_path.exists():
            continue

        url = CISA_ADVISORY_BASE + advisory_id
        # Retry with exponential backoff to ride out transient errors / rate limits.
        success = False
        for attempt in range(3):
            if download_file(url, local_path):
                success = True
                break
            wait = 2 ** attempt
            print(f"  Retry {advisory_id} in {wait}s...")
            time.sleep(wait)
        if success:
            downloaded_count += 1
            time.sleep(0.4)  # polite throttle between successful fetches

    total_cached = len(list(advisories_dir.glob("*.html")))
    print(
        f"Corpus download complete. Downloaded {downloaded_count} new advisories; "
        f"{total_cached} total cached."
    )
    if total_cached < 50:
        print(
            "WARNING: fewer than 50 advisories cached. The brief requires >= 50 "
            "real advisories. Re-run when network access to cisa.gov is available."
        )

if __name__ == "__main__":
    main()

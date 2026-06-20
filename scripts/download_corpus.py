import os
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

# Fallback CISA Advisory IDs in case RSS feed is empty or rate-limited
FALLBACK_ADVISORIES = [
    "icsa-24-123-01",  # Siemens / CyberPower
    "icsa-24-074-01",  # Siemens SIMATIC
    "icsa-24-046-01",  # Rockwell Automation
    "icsa-24-025-01",  # Schneider Electric EcoStruxure
    "icsa-23-353-01",  # Siemens SIMATIC S7-1500
    "icsa-23-339-01",  # Mitsubishi Electric
    "icsa-23-276-01",  # Rockwell Automation FactoryTalk
    "icsa-23-271-01",  # Siemens Ruggedcom
    "icsa-23-222-01",  # Schneider Electric Modicon
    "icsa-22-223-01",  # Siemens Desigo CC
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

def get_cisa_advisory_links_from_rss() -> list:
    """Fetch CISA RSS feed and extract advisory URLs."""
    url = "https://www.cisa.gov/news-events/ics-advisories/feed"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }
    
    print(f"Attempting to fetch CISA RSS feed from {url}...")
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        root = ET.fromstring(response.content)
        links = []
        # Find all link tags in the XML feed
        for item in root.findall('.//item'):
            link_elem = item.find('link')
            if link_elem is not None and link_elem.text:
                links.append(link_elem.text.strip())
        
        print(f"Found {len(links)} advisory links in RSS feed.")
        return links
    except Exception as e:
        print(f"Failed to fetch or parse RSS feed: {e}. Falling back to default list.")
        return []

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

    # 4. Download CISA ICS Advisories
    advisories_dir = config.RAW_DATA_DIR / "advisories"
    advisories_dir.mkdir(parents=True, exist_ok=True)
    
    links = get_cisa_advisory_links_from_rss()
    
    # If RSS feed didn't yield links, build them from fallbacks
    if not links:
        print("Using fallback CISA advisories list...")
        links = [f"https://www.cisa.gov/news-events/ics-advisories/{adv_id}" for adv_id in FALLBACK_ADVISORIES]
        
    print(f"Preparing to download/update {len(links)} CISA advisories...")
    downloaded_count = 0
    
    for link in links:
        parsed_url = urllib.parse.urlparse(link)
        path_parts = parsed_url.path.strip("/").split("/")
        if not path_parts:
            continue
        filename = path_parts[-1]
        if not filename.endswith(".html") and not filename.endswith(".xml"):
            filename = f"{filename}.html"
            
        local_path = advisories_dir / filename
        if not local_path.exists():
            # Add a small delay to avoid hammering the CISA server
            time.sleep(0.5)
            success = download_file(link, local_path)
            if success:
                downloaded_count += 1
        else:
            print(f"Advisory already exists: {local_path.name}")
            
    print(f"Corpus download complete. Downloaded {downloaded_count} new advisories.")

if __name__ == "__main__":
    main()

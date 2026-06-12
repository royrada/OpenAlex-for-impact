import csv
import requests
import time
import sys
import argparse
from pathlib import Path
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

# ---- USER SETTINGS ----
LEVEL = 1                  # default: 1 = summary CSV, 2 = detailed markdown
RECENT_PUBLICATIONS = 20   # only used for Level 2
MAX_WORKERS = 4            # parallelism for API calls

OPENALEX_BASE = "https://api.openalex.org"
EMAIL = "mailto:royrada@gmail.com"

# Simple in-memory caches
institution_cache = {}
count_cache = {}
recent_works_cache = {}

# ------------------------------------------------------------
# Helper: robust GET with retry and polite rate limiting
# ------------------------------------------------------------
def openalex_get(url, params, max_retries=5):
    attempt = 0
    while True:
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 429:
                retry_after = r.headers.get("Retry-After")
                wait = int(retry_after) if retry_after else 5
                time.sleep(wait)
                attempt += 1
                if attempt > max_retries:
                    raise RuntimeError("Too many 429 responses from OpenAlex")
                continue
            r.raise_for_status()
            return r
        except requests.exceptions.RequestException as e:
            attempt += 1
            if attempt > max_retries:
                raise
            time.sleep(2 ** attempt)  # exponential backoff


# ------------------------------------------------------------
# Helper: infer institution name from website URL
# ------------------------------------------------------------
def infer_name_from_website(website_url):
    try:
        parsed = urlparse(website_url)
        host = parsed.netloc.lower()
        # strip common prefixes
        for prefix in ["www.", "home.", "portal.", "web."]:
            if host.startswith(prefix):
                host = host[len(prefix):]
        # take the part before the first dot
        base = host.split(".")[0]
        # capitalize nicely
        return base.replace("-", " ").title()
    except Exception:
        return None


# ------------------------------------------------------------
# Helper: Fuzzy search institution with fallback
# ------------------------------------------------------------
def find_institution_id(org_name, website_address=None):
    key = (org_name, website_address)
    if key in institution_cache:
        return institution_cache[key]

    # First try org_name directly
    url = f"{OPENALEX_BASE}/institutions"
    params = {"search": org_name, "mailto": EMAIL}
    r = openalex_get(url, params)
    data = r.json()

    if data["meta"]["count"] > 0:
        inst = data["results"][0]
        result = (inst["id"], inst["display_name"])
        institution_cache[key] = result
        return result

    # Fallback: infer name from website
    if website_address:
        inferred = infer_name_from_website(website_address)
        if inferred:
            params = {"search": inferred, "mailto": EMAIL}
            r = openalex_get(url, params)
            data = r.json()
            if data["meta"]["count"] > 0:
                inst = data["results"][0]
                result = (inst["id"], inst["display_name"])
                institution_cache[key] = result
                return result

    institution_cache[key] = (None, None)
    return None, None


# ------------------------------------------------------------
# Helper: Get publication count
# ------------------------------------------------------------
def get_publication_count(inst_id):
    if inst_id in count_cache:
        return count_cache[inst_id]

    url = f"{OPENALEX_BASE}/works"
    params = {
        "filter": f"institutions.id:{inst_id}",
        "per-page": 1,
        "mailto": EMAIL
    }
    r = openalex_get(url, params)
    count = r.json()["meta"]["count"]
    count_cache[inst_id] = count
    return count


# ------------------------------------------------------------
# Helper: Get recent N publications (Level 2)
# ------------------------------------------------------------
def get_recent_publications(inst_id, n=RECENT_PUBLICATIONS):
    if inst_id in recent_works_cache:
        return recent_works_cache[inst_id]

    url = f"{OPENALEX_BASE}/works"
    params = {
        "filter": f"institutions.id:{inst_id}",
        "sort": "publication_date:desc",
        "per-page": n,
        "mailto": EMAIL
    }
    r = openalex_get(url, params)
    data = r.json()
    works = data["results"]
    recent_works_cache[inst_id] = works
    return works


# ------------------------------------------------------------
# Main processing
# ------------------------------------------------------------
def process_entities(input_csv, output_dir="output_dir"):
    print("Processing", input_csv)

    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)

    # Read input CSV
    with open(input_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        reader.fieldnames = [name.strip().lstrip("\ufeff") for name in reader.fieldnames]

        rows = []
        for row in reader:
            clean_row = {k.strip(): v for k, v in row.items()}
            rows.append(clean_row)

        print("CSV headers:", reader.fieldnames)

    if LEVEL == 1:
        run_level_1(rows, output_dir)
    elif LEVEL == 2:
        run_level_2(rows, output_dir)
    else:
        raise ValueError(f"Unsupported LEVEL: {LEVEL}")


# ------------------------------------------------------------
# Level 1: summary CSV with parallel requests
# ------------------------------------------------------------
def run_level_1(rows, output_dir):
    out_csv = output_dir / "publication_counts.csv"
    print("Running Level 1 (summary CSV)")

    # Prepare tasks
    def task(row):
        org = row["org_name"]
        website = row.get("WebsiteAddress", "")
        inst_id, inst_name = find_institution_id(org, website)
        if inst_id is None:
            return org, 0
        count = get_publication_count(inst_id)
        return org, count

    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_row = {executor.submit(task, row): row for row in rows}
        for future in as_completed(future_to_row):
            org, count = future.result()
            results.append((org, count))

    # Write output
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["org_name", "publication_count"])
        for org, count in results:
            writer.writerow([org, count])

    print(f"Level 1 CSV written to {out_csv}")


# ------------------------------------------------------------
# Level 2: detailed markdown with recent publications
# ------------------------------------------------------------
def run_level_2(rows, output_dir):
    out_md = output_dir / "detailed_publications.md"
    print("Running Level 2 (detailed markdown, recent publications only)")

    with open(out_md, "w", encoding="utf-8") as f:
        for row in rows:
            org = row["org_name"]
            website = row.get("WebsiteAddress", "")
            inst_id, inst_name = find_institution_id(org, website)

            f.write(f"# {org}\n\n")

            if inst_id is None:
                f.write("## No matching institution found in OpenAlex\n\n")
                continue

            count = get_publication_count(inst_id)
            f.write(f"## Number of Publications: {count}\n\n")

            # Input attributes
            f.write("## Input Attributes\n\n")
            for k, v in row.items():
                f.write(f"- **{k}**: {v}\n")
            f.write("\n")

            # Recent publications
            f.write(f"## Recent {RECENT_PUBLICATIONS} Publications\n\n")
            works = get_recent_publications(inst_id, RECENT_PUBLICATIONS)
            for w in works:
                title = w.get("title", "No title")
                doi = w.get("doi", "")
                pub_year = w.get("publication_year", "")

                primary_location = w.get("primary_location") or {}
                source = primary_location.get("source") or {}
                source_name = source.get("display_name", "")

                line = f"- {title}"
                if pub_year:
                    line += f" ({pub_year})"
                if source_name:
                    line += f" — {source_name}"
                if doi:
                    line += f" ({doi})"
                f.write(line + "\n")

            f.write("\n---\n\n")

    print(f"Level 2 Markdown written to {out_md}")

# ------------------------------------------------------------
# CLI handling (optional level override)
# ------------------------------------------------------------
def parse_args():
    parser = argparse.ArgumentParser(description="OpenAlex institution publication analysis")
    parser.add_argument("--level", type=int, choices=[1, 2],
                        help="Output level: 1 = summary CSV, 2 = detailed markdown")
    parser.add_argument("--input", type=str, default="input_csv.csv",
                        help="Input CSV file")
    parser.add_argument("--output_dir", type=str, default="output_dir",
                        help="Output directory")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    # Optional override of LEVEL from CLI
    if args.level is not None:
        LEVEL = args.level

    process_entities(args.input, output_dir=args.output_dir)

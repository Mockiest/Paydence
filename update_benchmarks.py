"""Controlled local benchmark updater. Run manually, never from the Streamlit app.

Currently automated: ACS B25064 state median gross rent.  The Census API requires a
user-supplied key.  EIA and NAIC files remain reviewed-manual imports because their
published state files do not have a stable, versioned machine endpoint in this project.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import date, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


DATA_DIR = Path(__file__).with_name("data")
RENT_PATH = DATA_DIR / "rent_benchmarks.json"
LOG_PATH = DATA_DIR / "update_benchmarks.log"
STATE_CODES = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY",
}


def log(message: str) -> None:
    line = f"{datetime.now().isoformat(timespec='seconds')} {message}"
    print(line)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def atomic_replace(path: Path, records: list[dict]) -> None:
    if not records:
        raise ValueError("Refusing to overwrite a valid benchmark file with no records.")
    backup_dir = DATA_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = backup_dir / f"{path.stem}-{datetime.now().strftime('%Y%m%d-%H%M%S')}{path.suffix}"
        shutil.copy2(path, backup)
        log(f"Backed up {path.name} to {backup.name}")
    candidate = path.with_suffix(".json.tmp")
    candidate.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    candidate.replace(path)


def fetch_acs_rent(api_key: str, year: int) -> list[dict]:
    params = {"get": "NAME,B25064_001E", "for": "state:*", "key": api_key}
    url = f"https://api.census.gov/data/{year}/acs/acs1?{urlencode(params)}"
    try:
        with urlopen(url, timeout=30) as response:  # nosec B310: fixed official HTTPS origin
            data = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, json.JSONDecodeError) as error:
        raise RuntimeError(f"ACS download failed: {error}") from error
    if not isinstance(data, list) or len(data) < 52:
        raise RuntimeError("ACS response did not contain all 50 states and DC.")
    headers, rows = data[0], data[1:]
    positions = {name: headers.index(name) for name in ("NAME", "B25064_001E", "state")}
    records = []
    seen = set()
    for row in rows:
        fips = row[positions["state"]]
        value = row[positions["B25064_001E"]]
        if fips not in STATE_CODES or not value.isdigit() or int(value) <= 0:
            continue
        state = STATE_CODES[fips]
        seen.add(state)
        records.append({
            "category": "rent", "state": state, "geography_type": "state", "year": year,
            "monthly_value": float(value), "unit": "renter_household",
            "source": "U.S. Census Bureau American Community Survey, table B25064",
            "source_url": f"https://data.census.gov/table/ACSDT1Y{year}.B25064",
            "date_accessed": date.today().isoformat(),
            "notes": "Median gross rent for renter-occupied housing units paying cash rent; includes estimated utilities and fuels.",
            "methodology_note": "ACS 1-year estimate. Compare only with full-household rent that includes utilities.",
            "confidence": "high", "includes_utilities": True,
        })
    if len(seen) != 51:
        raise RuntimeError(f"ACS validation failed: expected 51 jurisdictions, received {len(seen)}.")
    return sorted(records, key=lambda record: record["state"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Update reviewed Paydence benchmark files from approved official sources.")
    parser.add_argument("--census-api-key", default=os.getenv("CENSUS_API_KEY"), help="Census API key; alternatively set CENSUS_API_KEY.")
    parser.add_argument("--acs-year", default=2024, type=int, help="ACS 1-year dataset year to import.")
    args = parser.parse_args()
    DATA_DIR.mkdir(exist_ok=True)
    missing = []
    if not args.census_api_key:
        missing.append("rent (set CENSUS_API_KEY to download ACS state records)")
    else:
        try:
            records = fetch_acs_rent(args.census_api_key, args.acs_year)
            # Keep the reviewed national fallback so "Prefer not to say" stays useful.
            try:
                existing = json.loads(RENT_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                existing = []
            records.extend(record for record in existing if record.get("geography_type") == "national")
            atomic_replace(RENT_PATH, records)
            log(f"Updated rent_benchmarks.json with {len(records)} ACS state records for {args.acs_year}.")
        except (RuntimeError, ValueError) as error:
            log(f"Rent update failed safely: {error}")
            missing.append("rent (download or validation failed; existing file retained)")
    missing.extend([
        "electricity (review the EIA state residential average monthly bill release, validate units, then import manually)",
        "auto insurance (review the NAIC state expenditure table, validate annual-per-vehicle units, then import manually)",
        "regional spending (no reviewed source file is bundled yet)",
    ])
    print("Categories not updated:")
    for category in missing:
        print(f"- {category}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

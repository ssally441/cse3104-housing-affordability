"""Build the ACS income table and an auditable Zillow-to-CBSA crosswalk.

Uses only the Python standard library. Run from any directory with Python 3.11+.
The input snapshots and their download URLs are documented in README.md.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
YEARS = (2019, 2021, 2022, 2023, 2024)


def read_csv(path: Path, delimiter: str = ",", encoding: str = "utf-8-sig"):
    with path.open(newline="", encoding=encoding) as handle:
        yield from csv.DictReader(handle, delimiter=delimiter)


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def numeric(value: str) -> int | None:
    try:
        result = int(value)
    except (TypeError, ValueError):
        return None
    return result if result >= 0 else None


def load_acs():
    income = []
    metro_by_year = {}
    counts = {}
    for year in YEARS:
        geo_file = RAW / f"Geos{year}1YR.{ 'csv' if year == 2019 else 'txt'}"
        delimiter = "," if year == 2019 else "|"
        encoding = "latin-1" if year == 2019 else "utf-8-sig"
        geos = {}
        excluded_micro = 0
        for row in read_csv(geo_file, delimiter, encoding):
            if row["SUMLEVEL"] != "310" or row["COMPONENT"] != "00":
                continue
            if row["NAME"].endswith("Micro Area"):
                excluded_micro += 1
                continue
            if not row["NAME"].endswith("Metro Area"):
                continue
            cbsa = row["CBSA"]
            geo_id = row["DADSID"] if year == 2019 else row["GEO_ID"]
            assert len(cbsa) == 5 and cbsa.isdigit(), (year, cbsa)
            assert geo_id.endswith(cbsa), (year, geo_id, cbsa)
            assert geo_id not in geos, (year, geo_id)
            geos[geo_id] = {"cbsa_code": cbsa, "acs_name": row["NAME"]}
        data = {}
        for row in read_csv(RAW / f"acsdt1y{year}-b19013.dat", "|"):
            geo_id = row["GEO_ID"]
            if geo_id not in geos:
                continue
            estimate = numeric(row["B19013_E001"])
            moe = numeric(row["B19013_M001"])
            data[geo_id] = {
                **geos[geo_id],
                "year": year,
                "median_household_income": estimate if estimate and estimate > 0 else "",
                "income_moe": moe if moe is not None else "",
                "acs_geo_id": geo_id,
                "income_status": "valid" if estimate and estimate > 0 else "missing_or_suppressed",
            }
        assert len(data) == len(geos), (year, len(data), len(geos))
        codes = [row["cbsa_code"] for row in data.values()]
        assert len(codes) == len(set(codes)), year
        income.extend(data.values())
        metro_by_year[year] = {row["cbsa_code"]: row for row in data.values()}
        counts[year] = {
            "metro_rows": len(data),
            "micro_excluded": excluded_micro,
            "valid_income": sum(row["income_status"] == "valid" for row in data.values()),
        }
    income.sort(key=lambda row: (row["cbsa_code"], row["year"]))
    return income, metro_by_year, counts


def load_zillow_crosswalk():
    by_id = defaultdict(lambda: {"codes": set(), "names": set(), "counties": set()})
    for row in read_csv(RAW / "CountyCrossWalk_Zillow.csv", encoding="latin-1"):
        region_id = row["MetroRegionID_Zillow"].strip()
        if not region_id:
            continue
        item = by_id[region_id]
        item["codes"].add(row["CBSACode"].strip().zfill(5))
        item["names"].add(row["MetroName_Zillow"].strip())
        item["counties"].add(row["FIPS"].strip())
    return by_id


def load_relationship():
    by_old = defaultdict(list)
    for row in read_csv(RAW / "acs23_cbsa20_cbsa23_natl.txt", "|"):
        old = row["GEOID_CBSA_20"]
        if old:
            by_old[old].append(row)
    return by_old


def modern_code(old_code, rel_rows, modern_metros):
    """Prefer unchanged code; otherwise use the largest official metro overlap."""
    candidates = defaultdict(int)
    new_area = {}
    for row in rel_rows:
        code = row["GEOID_CBSA_23"]
        if code in modern_metros:
            candidates[code] += int(row["AREALAND_PART"] or 0)
            new_area[code] = int(row["AREALAND_CBSA_23"] or 0)
    if old_code in candidates:
        code = old_code
    elif candidates:
        code = max(candidates, key=candidates.get)
    else:
        return "", 0, 0
    old_area = int(rel_rows[0]["AREALAND_CBSA_20"] or 0)
    overlap = candidates[code]
    return code, (overlap / old_area if old_area else 0), (overlap / new_area[code] if new_area[code] else 0)


def make_crosswalk(regions, official, relationship, metro_by_year):
    crosswalk = []
    unmatched = []
    for region in regions:
        rid = region["zillow_region_id"]
        name = region["region_name"]
        source = official.get(rid)
        if not source or len(source["codes"]) != 1:
            unmatched.append({"zillow_region_id": rid, "zillow_name": name, "reason": "missing_or_ambiguous_official_zillow_crosswalk"})
            continue
        old = next(iter(source["codes"]))
        rel = relationship.get(old, [])
        if not rel:
            unmatched.append({"zillow_region_id": rid, "zillow_name": name, "reason": "missing_census_2020_2023_relationship"})
            continue
        new, old_share, new_share = modern_code(old, rel, metro_by_year[2024])
        if not new:
            unmatched.append({"zillow_region_id": rid, "zillow_name": name, "reason": "no_2023_metro_successor"})
            continue
        present = all(old in metro_by_year[y] for y in (2019, 2021, 2022)) and all(new in metro_by_year[y] for y in (2023, 2024))
        stable = old_share >= 0.99 and new_share >= 0.99
        source_label_differs = name not in source["names"]
        notes = []
        if old != new:
            notes.append("CBSA code changed in 2023")
        if source_label_differs:
            notes.append("Published Zillow crosswalk label differs from supplied Zillow snapshot; inspect ACS title")
        shared = {
            "zillow_region_id": rid,
            "zillow_name": name,
            "zillow_crosswalk_name": "; ".join(sorted(source["names"])),
            "zillow_counties_in_crosswalk": len(source["counties"]),
            "match_method": "Zillow published CountyCrossWalk_Zillow.csv; Census 2020-to-2023 CBSA relationship",
            "old_cbsa_code": old,
            "new_cbsa_code": new,
            "old_area_retained_fraction": f"{old_share:.6f}",
            "new_area_from_old_fraction": f"{new_share:.6f}",
            "cross_year_comparable_2020_2023": str(stable),
            "review_status": "mapped_stable_2020_2023" if stable and present else "mapped_boundary_change_review" if present else "income_year_missing",
            "zillow_source_label_differs": str(source_label_differs),
            "notes": "; ".join(notes),
        }
        for code, start, end, year in ((old, 2019, 2022, 2022), (new, 2023, 2024, 2024)):
            crosswalk.append({**shared, "cbsa_code": code, "acs_name": metro_by_year[year].get(code, {}).get("acs_name", ""), "valid_from_year": start, "valid_to_year": end})
    crosswalk.sort(key=lambda r: (r["zillow_region_id"], r["valid_from_year"]))
    assert len({(r["zillow_region_id"], r["valid_from_year"]) for r in crosswalk}) == len(crosswalk)
    return crosswalk, unmatched


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    income, metro_by_year, acs_counts = load_acs()
    all_regions = list(read_csv(INTERIM / "zillow_sample_candidates.csv"))
    top = list(read_csv(INTERIM / "zillow_top100_candidates_for_nick.csv"))
    assert len(top) == 100 and len({r["zillow_region_id"] for r in top}) == 100
    official = load_zillow_crosswalk()
    relationship = load_relationship()
    crosswalk, unmatched = make_crosswalk(all_regions, official, relationship, metro_by_year)
    top_ids = {r["zillow_region_id"] for r in top}
    top_crosswalk = [r for r in crosswalk if r["zillow_region_id"] in top_ids]
    top_unmatched = [r for r in unmatched if r["zillow_region_id"] in top_ids]
    income_fields = ["cbsa_code", "year", "acs_name", "median_household_income", "income_moe", "acs_geo_id", "income_status"]
    crosswalk_fields = ["zillow_region_id", "zillow_name", "zillow_crosswalk_name", "zillow_counties_in_crosswalk", "cbsa_code", "acs_name", "valid_from_year", "valid_to_year", "match_method", "review_status", "old_cbsa_code", "new_cbsa_code", "old_area_retained_fraction", "new_area_from_old_fraction", "cross_year_comparable_2020_2023", "zillow_source_label_differs", "notes"]
    write_csv(PROCESSED / "income_annual_2019_2024.csv", income, income_fields)
    write_csv(INTERIM / "geography_crosswalk.csv", crosswalk, crosswalk_fields)
    write_csv(INTERIM / "geography_crosswalk_top100.csv", top_crosswalk, crosswalk_fields)
    write_csv(REPORTS / "unmatched_zillow_regions.csv", unmatched, ["zillow_region_id", "zillow_name", "reason"])

    mapping = {(r["zillow_region_id"], year): r for r in top_crosswalk for year in YEARS if int(r["valid_from_year"]) <= year <= int(r["valid_to_year"])}
    coverage = []
    for z in top:
        for year in YEARS:
            match = mapping.get((z["zillow_region_id"], year))
            acs = metro_by_year[year].get(match["cbsa_code"]) if match else None
            coverage.append({
                "zillow_region_id": z["zillow_region_id"], "zillow_name": z["region_name"], "size_rank_zhvi": z["size_rank_zhvi"],
                "year": year, "cbsa_code": match["cbsa_code"] if match else "", "acs_name": acs["acs_name"] if acs else "",
                "median_household_income": acs["median_household_income"] if acs else "", "income_moe": acs["income_moe"] if acs else "",
                "review_status": match["review_status"] if match else "unmatched",
                "cross_year_comparable_2020_2023": match["cross_year_comparable_2020_2023"] if match else "False",
            })
    assert len(coverage) == 500
    assert len({(r["zillow_region_id"], r["year"]) for r in coverage}) == 500
    write_csv(PROCESSED / "top100_income_coverage.csv", coverage, ["zillow_region_id", "zillow_name", "size_rank_zhvi", "year", "cbsa_code", "acs_name", "median_household_income", "income_moe", "review_status", "cross_year_comparable_2020_2023"])

    # A fixed 100-region candidate set that passes housing coverage, income
    # coverage, and the published 2020-to-2023 CBSA land-overlap check.
    first_period = {r["zillow_region_id"]: r for r in crosswalk if r["valid_from_year"] == 2019}
    eligible = sorted(
        (r for r in all_regions if r["eligible_housing_5_years"] == "True"),
        key=lambda r: (float(r["size_rank_zhvi"] or "inf"), r["zillow_region_id"]),
    )
    selected = []
    for z in eligible:
        match = first_period.get(z["zillow_region_id"])
        if not match or match["cross_year_comparable_2020_2023"] != "True":
            continue
        if any(not metro_by_year[year].get(match["old_cbsa_code"] if year < 2023 else match["new_cbsa_code"], {}).get("median_household_income") for year in YEARS):
            continue
        selected.append(z)
        if len(selected) == 100:
            break
    assert len(selected) == 100, f"Only {len(selected)} stable, fully covered candidate regions"
    selected_ids = {z["zillow_region_id"] for z in selected}
    assert len({first_period[rid]["old_cbsa_code"] for rid in selected_ids}) == 100
    assert len({first_period[rid]["new_cbsa_code"] for rid in selected_ids}) == 100
    selected_rows = []
    selected_income = []
    for z in selected:
        m = first_period[z["zillow_region_id"]]
        selected_rows.append({"zillow_region_id": z["zillow_region_id"], "zillow_name": z["region_name"], "size_rank_zhvi": z["size_rank_zhvi"], "old_cbsa_code": m["old_cbsa_code"], "new_cbsa_code": m["new_cbsa_code"], "old_area_retained_fraction": m["old_area_retained_fraction"], "new_area_from_old_fraction": m["new_area_from_old_fraction"], "original_top100": z["in_zhvi_top100"], "review_status": m["review_status"]})
        for year in YEARS:
            code = m["old_cbsa_code"] if year < 2023 else m["new_cbsa_code"]
            a = metro_by_year[year][code]
            selected_income.append({"zillow_region_id": z["zillow_region_id"], "zillow_name": z["region_name"], "size_rank_zhvi": z["size_rank_zhvi"], **a})
    assert len(selected_income) == 500
    write_csv(INTERIM / "provisional_fixed100_stable_candidates.csv", selected_rows, ["zillow_region_id", "zillow_name", "size_rank_zhvi", "old_cbsa_code", "new_cbsa_code", "old_area_retained_fraction", "new_area_from_old_fraction", "original_top100", "review_status"])
    write_csv(PROCESSED / "provisional_fixed100_income_5years.csv", selected_income, ["zillow_region_id", "zillow_name", "size_rank_zhvi", *income_fields])
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in RAW.iterdir() if p.is_file()}
    summary = {
        "acs_by_year": acs_counts,
        "acs_income_rows": len(income),
        "zillow_regions": len(all_regions),
        "official_zillow_crosswalk_regions": len(official),
        "mapped_zillow_regions": len(crosswalk) // 2,
        "unmatched_zillow_regions": len(unmatched),
        "top100_mapped_regions": len(top_crosswalk) // 2,
        "top100_unmatched_regions": len(top_unmatched),
        "top100_complete_income_rows": sum(bool(r["median_household_income"]) for r in coverage),
        "top100_2020_2023_stable_regions": sum(r["cross_year_comparable_2020_2023"] == "True" for r in top_crosswalk if r["valid_from_year"] == 2019),
        "top100_cbsa_code_changes": sorted({r["zillow_name"] for r in top_crosswalk if r["old_cbsa_code"] != r["new_cbsa_code"]}),
        "top100_zillow_crosswalk_label_differences": sorted({r["zillow_name"] for r in top_crosswalk if r["zillow_source_label_differs"] == "True"}),
        "provisional_fixed100_regions": len(selected),
        "provisional_fixed100_original_top100": sum(z["zillow_region_id"] in top_ids for z in selected),
        "provisional_fixed100_income_rows": len(selected_income),
        "raw_sha256": hashes,
    }
    (REPORTS / "nick_validation.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "raw_sha256"}, indent=2))


if __name__ == "__main__":
    main()

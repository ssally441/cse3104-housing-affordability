# Zillow Housing Coverage and Sample Review

## Completed extensions
The housing-only candidate list contains 907 regions. There are 296 regions meeting the 10-month rule in all five income-analysis years (2019, 2021, 2022, 2023, 2024), compared with 278 under a 12-month rule. The supplied ZHVI top 100 contain 100 five-year housing candidates under the current rule. Nick must still confirm ACS availability and geographic comparability. SizeRank is from the supplied snapshot, not a verified 2019 population ranking.

## Coverage threshold
Ten months is a transparent completeness convention, not an externally validated optimum. It retains near-complete years while rejecting years with substantial gaps. See zillow_threshold_comparison.csv for five-year and six-year results, both overall and within the top 100. The affected-region file lists all accepted region-years removed by a strict 12-month rule. For records accepted under both rules, annual values do not change; the sample changes.

## San Jose example
San Jose lacks September 2022 ZHVI. Its 11 observed months yield an annual mean of $1,455,840.52. An illustrative September value equal to the mean of August and October would yield $1,454,795.18, a difference of -0.072%. This calculation does not establish the true missing value or prove negligible bias. It is a local sensitivity example only; no production values were filled. The original 12 monthly records are in zillow_san_jose_2022_monthly.csv.

## Rent missingness
The rent-pattern report covers the 740 regions supplied in ZORI, not all 907 regions in the housing union. It records first and last observed months and partitions missing months into leading, internal, and trailing gaps. Entirely empty histories assign all 72 missing months to the leading bucket solely for additive accounting; their separate pattern label prevents interpreting them as measured late starts. There are 177 regions without any rent observations in the study period. Late starts describe observed coverage, not a proven explanation for why data is missing. Regions absent from ZORI entirely are identifiable in the region table as left_only.

## Fixed sample and changing coverage
The fixed five-year housing table contains 500 rows for 100 candidate regions. A separate six-year table retains 2020 for housing-only trends. Neither table includes income or confirms consistent historical geographic boundaries. Once Nick finalizes the ACS crosswalk, the group must freeze its final common sample and regenerate analysis tables.
The sample-composition comparison reports unweighted means across metros, not national housing indexes or household-weighted estimates. The available-each-year sample changes membership; comparisons with the fixed sample mix composition and selection effects and are not causal estimates. Check the region-count column before drawing trend conclusions.

## Monthly change review
An absolute change of at least 5% between adjacent, nonmissing calendar months triggers review. The threshold is a screening heuristic and does not establish an error. Missing months are never bridged or forward filled. There are 41 flags, including 1 in the supplied ZHVI top 100. All remain pending, and all original values are retained. For each flag, check the original input and neighboring months; then record evidence and a decision in a separate review-decisions file so regeneration does not erase human notes. Flag absence does not establish error-free data.

## Team handoff
- Nick: use zillow_sample_candidates.csv and zillow_top100_candidates_for_nick.csv to prioritize ACS matching, with the full candidate list available for replacements.
- Sally: use the existing annual master table for integration; preserve unique keys and source units.
- Tina: use fixed candidate tables for preliminary housing exploration, and finalize income-based figures only after ACS review. Use the threshold and sample-composition reports to explain methods.

## Progress report addition
We extended the housing pipeline with a five-year candidate coverage assessment, a comparison of 10- and 12-month completeness thresholds, and a classification of rental-data missingness. We prepared a fixed housing-only candidate sample and flagged unusually large consecutive-month changes for review without modifying the source values. The candidate sample remains subject to ACS income coverage and geographic matching.

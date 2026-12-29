# Checks C11-C13 reproduced from the headline collection

Index: 17843 rows. Written by `checks/headline_index_checks.py` on 01.11.2026. Counts only.

## C11 Version structure

| figure | computed | protocol | |
|---|---|---|---|
| distinct story IDs | 16981 | 16981 | ✓ |
| base IDs | 15210 | 15210 | ✓ |
| base IDs with more than one version | 766 | 766 | ✓ |
| items with an UPDATE, REFILE, RPT or CORRECTED prefix | 2201 | 2201 | ✓ |
|   of these, no unprefixed item under their base ID | 2166 | 2166 | ✓ |
| test-2 pairs without the template rule | 3261 | 3261 | ✓ |
|   in groups (headline stems) | 844 | 844 | ✓ |
|   kept by the adopted rule (more than four days) | 924 | 924 | ✓ |
|   removed by it | 2337 | 2337 | ✓ |
| template stems | 59 | 59 | ✓ |
|   kept by the burst rule | 912 | 912 | ✓ |
|   kept by the span rule | 894 | 894 | ✓ |
|   pairs where adopted and burst rules differ | 16 | 16 | ✓ |
|   kept by the adopted rule only, by label | {'ANALYSIS': 2, 'DIARY': 12} | {'ANALYSIS': 2, 'DIARY': 12} | ✓ |
|   kept by the burst rule only, by label | {'POLL': 2} | {'POLL': 2} | ✓ |

## C12 Withdrawal status

| figure | computed | protocol | |
|---|---|---|---|
| stored raw headline responses | 1378 | 1378 | ✓ |
|   carrying pubStatus anywhere | 0 | 0 | ✓ |
| withdrawal advisories in the index | 2 | 2 | ✓ |

## C13 Timestamps and archive format

| figure | computed | protocol | |
|---|---|---|---|
| rows whose versionCreated falls on the queried day | 17843 | 17843 | ✓ |
| rows whose firstCreated falls on the queried day | 17236 | 17236 | ✓ |
| old-format story IDs | 12072 | 12072 | ✓ |
|   firstCreated earlier / equal / later | [10388, 0, 1684] | [10388, 0, 1684] | ✓ |
| new-format story IDs | 4909 | 4909 | ✓ |
|   firstCreated earlier / equal / later | [1787, 3122, 0] | [1787, 3122, 0] | ✓ |
| multi-version base IDs that are new format | 766 of 766 | 766 of 766 | ✓ |
|   versions disagreeing on firstCreated | 490 | 490 | ✓ |
|   their spread: median minutes | 1.6 | 1.6 | ✓ |
|   their spread: maximum | 0 days 06:08:07 | 0 days 06:08:07 | ✓ |
| rule: versionCreated used for later values | 1684 | 1684 | ✓ |
| rule: placeholders | 2 | 2 | ✓ |
| rule: records flagged for review | 20 | 20 | ✓ |
|   standing pages / alerts | [12, 8] | [12, 8] | ✓ |
| E2 outside the windows: stories / records | [69, 75] | [69, 75] | ✓ |
|   of these stories, new format | 2 | 2 | ✓ |
| E2 no version in the period: stories / records | [16, 16] | [16, 16] | ✓ |
| records placed in another meeting than their query day | 3 | 3 | ✓ |

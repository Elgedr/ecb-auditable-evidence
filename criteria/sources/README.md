# ECB sources for the criteria

| File | What it is |
| --- | --- |
| `ecb_statements_sample13.pdf` | The 13 ECB "Combined monetary policy decisions and statement" documents used to derive the criteria, in one file: 8 Sep 2022, 2 Feb 2023, 4 May 2023, 27 Jul 2023, 26 Oct 2023, 25 Jan 2024, 11 Apr 2024, 18 Jul 2024, 17 Oct 2024, 30 Jan 2025, 24 Jul 2025, 18 Dec 2025, 19 Mar 2026. SHA-256 `87cb2a5f5d94fa09902703b19702e173a1f3bf82dc6012be686dd7193379ab82`. |
| `ecb_accounts_derivation6.pdf` | The six ECB "Account of the monetary policy meeting" documents used to derive the criteria, in one file, printed from the ECB website (each page carries the print date and the page's address): 7-8 Sep 2022, 13-14 Sep 2023, 13-14 Dec 2023, 5-6 Jun 2024, 23-24 Jul 2025, 18-19 Mar 2026. SHA-256 `34e28f19b963070f971dae19d1d5b2c50e266c377ccd920fa74fe8b97400087a`. |

Source: European Central Bank, www.ecb.europa.eu. Each document carries the ECB notice "Reproduction is permitted provided that the source is acknowledged."

The criteria are derived in Section 5.2 of the thesis. The term counts in Section 4.4 come from `checks/statement_counts.py` (the statements) and `checks/account_counts.py` (the Accounts).

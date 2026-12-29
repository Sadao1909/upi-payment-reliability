# Power BI Desktop

The editable report contains Reliability and Merchant risk pages in the Project 1 minimalist consulting style. It uses native visuals, one-way relationships, typed local import partitions, a disconnected numeric scenario and an isolated matched-cohort snapshot.

## Open

- **With the delivered data.** Extract the project, then run `Open dashboard.ps1` from the project root in PowerShell. Refresh in Desktop if prompted.
- **If PowerShell scripts are disabled.** Open the PBIP in Desktop. In Transform data > Edit parameters, set `DataFolder` to the extracted `dashboard/data` folder, then apply changes and refresh.
- **From GitHub.** Build inputs and set the local data path with `python -m upi --configure-dashboard`. Open `dashboard/UPI.pbip` and click Home > Refresh. Keep the `.Report` and `.SemanticModel` folders adjacent to the PBIP.
- Opening the PBIP does not require a Power BI Service workspace or credentials. Use a recent Power BI Desktop version with PBIP and PBIR support. The parameter points only at the local generated CSVs.

## Interact and check

1. On Reliability, check 188,505 attempts, 92.43% success, ₹5,856,420.59 failed attempt value and ₹494,277.01 route-eligible principal.
2. Set Route A. Verify 75,794 attempts and 69,625 successes, yielding 91.86%. Clear the slicer before taking a full-period view.
3. On Merchant risk, review 362 runs for 246 distinct flagged merchants, 335 mature runs and 60 quiet outcomes. The fixed matched cards show 138 pairs, 21.01% exposed quiet and 0.00% control quiet.
4. The numeric slider uses its upper selected handle. Verify ₹98,855.40 at 20%, ₹172,996.95 at 35% and ₹247,138.51 at 50%. Clearing the filter returns the 35% default.
5. Run `dashboard/UPI.SemanticModel/DAXQueries/Reconcile.dax` in DAX query view for granular validation, including bank/city slices. Use the version supported by your Desktop release.

The static PDF shows the current viewport. Scroll the heatmap horizontally for all 24 hours and the tables vertically for all rows in Power BI Desktop.

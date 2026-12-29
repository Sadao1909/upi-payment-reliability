# Validation evidence

| Gate | Evidence |
| --- | --- |
| Data contract | 188,505 observed attempts. No failed validation rules. The seven-day fixture covers a tied timestamp, a success reset, exact-boundary activity, a one-second-late return and a censored outcome. [Python profile](python-results.json) |
| PostgreSQL execution | All schema, views and read queries ran on PostgreSQL 17.5 embedded through PGlite 0.3.14. Reconciliation covered 96 route-hour cells, 362 run events, 138 matched pairs and three routing scenario values. [PostgreSQL evidence](sql-reconciliation.json) |
| SQL query plan | A warm, seven-run merchant-range lookup returned 274 rows. Median client wall time was 77.95 ms before and 19.52 ms after a composite index. PostgreSQL switched from a sequential scan to a bitmap heap scan with the composite index. The sampled plan used 3,096 versus 251 shared hit blocks. This is a single local WebAssembly benchmark and does not estimate production latency. |
| Power BI model | 20 DAX values from the local Analysis Services model agreed with Python and PostgreSQL. The live Route A slicer changed the Reliability cards to 75,794 attempts and 91.86% success and filtered the heatmap to one route. The live recovery input changed the scenario to ₹148,283.10 at 30%. Clearing the interactions restored baseline. [DAX evidence](powerbi-reconciliation.json) |
| Exploration | The checked-in notebook executed against the generated analysis and validation outputs. [Analysis notebook](../notebooks/01_analysis.ipynb) |

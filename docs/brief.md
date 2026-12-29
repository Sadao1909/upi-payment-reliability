# UPI payment reliability and merchant retention

**Decision.** Prioritize incident investigations, merchant outreach and a narrow fallback routing pilot.

**Approach.** Use four observed NPCI August 2025 aggregate rows to calibrate a 90-day switch simulation. Separate attempt and payment grain, compare mature merchant outcomes within size-tier and week strata, and count unresolved eligible principal once per payment. Independently reconcile using pandas and PostgreSQL.

| Verified result | Implication |
| --- | --- |
| 92.43% success across 188,505 attempts. 94.14% eventual success across 185,081 payment references. | Track attempt reliability and final settlement outcomes separately in a live system. |
| 29 of 138 matched flagged merchants went quiet for seven days versus 0 of 138 with no observed qualifying run. | Trial outreach at the third failed attempt and measure actual incremental return. The simulation deliberately plants inactivity. |
| ₹494,277 in eligible principal. At 35% recovery the modeled gross value is ₹172,997. | Pilot fallback only on route-eligible errors and check settled incremental value, reversal and duplicate-debit rates. |

**Recommendation.** Start with a limited routing pilot on technical errors and a separate merchant outreach holdout. Use real switch and settlement logs to set a baseline and measure lift.

**Scope.** Fictional routes, merchants and payment outcomes. NPCI aggregate rates are the only observed external figures. The recovery estimate excludes fees and cannot be used as a production forecast.

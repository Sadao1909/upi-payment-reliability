"""Hand-worked fixtures for the financial and merchant-risk rules."""

import unittest

import pandas as pd

from upi.analyze import risk_events
from upi.transform import END_SECONDS, HORIZON


class RiskRules(unittest.TestCase):
    def test_third_failure_ties_inclusive_boundary_and_censoring(self):
        rows = [
            (1, 1, 10, "FAILED"),
            (1, 2, 10, "FAILED"),
            (1, 3, 10, "FAILED"),
            (1, 4, 10 + HORIZON, "FAILED"),
            (2, 5, 10, "FAILED"),
            (2, 6, 15, "SUCCESS"),
            (2, 7, 20, "FAILED"),
            (2, 8, 21, "FAILED"),
            (2, 9, 22, "FAILED"),
            (2, 10, 23 + HORIZON, "SUCCESS"),
            (3, 11, END_SECONDS - HORIZON - 2, "FAILED"),
            (3, 12, END_SECONDS - HORIZON - 1, "FAILED"),
            (3, 13, END_SECONDS - HORIZON, "FAILED"),
            (4, 14, 10, "FAILED"),
            (4, 15, 10, "FAILED"),
            (4, 16, 10, "FAILED"),
            (4, 17, 10, "SUCCESS"),
        ]
        fixture = pd.DataFrame(
            rows, columns=["merchant_id", "transaction_id", "elapsed", "payment_status"]
        ).assign(date_key=20260101)
        actual = risk_events(fixture)
        self.assertEqual(actual["transaction_id"].tolist(), [3, 9, 13, 16])
        self.assertEqual(actual["mature"].tolist(), [1, 1, 0, 1])
        self.assertEqual(actual["quiet"].fillna(-1).tolist(), [0, 1, -1, 0])


if __name__ == "__main__":
    unittest.main()

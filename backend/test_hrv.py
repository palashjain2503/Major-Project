import unittest

from app.hrv import classify_activity, clean_ibi_series, compute_hrv_metrics


class HrvTests(unittest.TestCase):
    def test_clean_ibi_series_drops_out_of_range_and_ectopic_beats(self):
        raw = [800, 810, 50, 790, 3000, 805, 2400]
        cleaned = clean_ibi_series(raw)
        self.assertTrue(all(300 <= v <= 2000 for v in cleaned))
        self.assertNotIn(50, cleaned)
        self.assertNotIn(3000, cleaned)

    def test_compute_hrv_metrics_on_stable_series(self):
        ibis = [800.0] * 20
        metrics = compute_hrv_metrics(ibis)
        self.assertEqual(metrics["rmssd"], 0.0)
        self.assertEqual(metrics["sdnn"], 0.0)
        self.assertAlmostEqual(metrics["mean_hr"], 75.0, places=1)
        self.assertEqual(metrics["usable_beats"], 20)

    def test_compute_hrv_metrics_with_variability_yields_positive_rmssd(self):
        ibis = [780, 820, 760, 840, 770, 830, 790, 810]
        metrics = compute_hrv_metrics(ibis)
        self.assertGreater(metrics["rmssd"], 0)
        self.assertGreater(metrics["sdnn"], 0)
        self.assertTrue(0 <= metrics["recovery_score"] <= 100)

    def test_compute_hrv_metrics_insufficient_data(self):
        metrics = compute_hrv_metrics([800, 810])
        self.assertIsNone(metrics["rmssd"])
        self.assertIn("note", metrics)

    def test_classify_activity_by_calorie_rate(self):
        self.assertEqual(classify_activity(60, 100), "Rest / Recovery")
        self.assertEqual(classify_activity(60, 360), "Light")
        self.assertEqual(classify_activity(60, 600), "Moderate")
        self.assertEqual(classify_activity(60, 900), "Vigorous")

    def test_classify_activity_missing_inputs(self):
        self.assertIsNone(classify_activity(None, 100))
        self.assertIsNone(classify_activity(30, None))
        self.assertIsNone(classify_activity(0, 100))


if __name__ == "__main__":
    unittest.main()

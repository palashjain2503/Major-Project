import unittest
from datetime import datetime

from app.sleep_inference import suppress_short_false_wake_runs
from app.sleep_timing import (
    analyze_sleep_sequence,
    calculate_final_awakening,
    calculate_sleep_onset,
    circular_mean_time,
    minutes_to_time,
    time_to_minutes,
)


class SleepTimingTests(unittest.TestCase):
    def test_time_conversion_handles_midnight_crossing(self):
        self.assertEqual(minutes_to_time(0), "00:00")
        self.assertEqual(minutes_to_time(1442), "00:02")
        self.assertEqual(time_to_minutes("23:50"), 23 * 60 + 50)

    def test_circular_mean_wraps_around_midnight(self):
        midpoint = circular_mean_time(["23:50", "00:10"])
        self.assertIsNotNone(midpoint)
        self.assertLess(abs(midpoint - 0.0), 1.0)

    def test_sleep_onset_and_final_awakening_use_sustained_windows(self):
        sequence = (
            ["Wake"] * 25
            + ["N1"] * 20
            + ["Wake"] * 5
            + ["N2"] * 20
            + ["Wake"] * 21
        )

        onset = calculate_sleep_onset(sequence, sustained_minutes=10)
        final_awakening = calculate_final_awakening(sequence, sustained_minutes=10)

        self.assertIsNotNone(onset)
        self.assertIsNotNone(final_awakening)
        self.assertEqual(onset.index, 25)
        self.assertEqual(final_awakening.index, 70)

    def test_analysis_returns_clock_times_across_midnight(self):
        sequence = (
            ["Wake"] * 25
            + ["N1"] * 20
            + ["Wake"] * 5
            + ["N2"] * 20
            + ["Wake"] * 21
        )

        analysis = analyze_sleep_sequence(
            sequence,
            epoch_duration_seconds=30,
            sustained_sleep_minutes=10,
            sustained_wake_minutes=10,
            recording_start_time=datetime(2026, 8, 18, 23, 50),
        )

        self.assertEqual(analysis["sleep_onset"], "00:02")
        self.assertEqual(analysis["final_awakening"], "00:25")
        self.assertAlmostEqual(analysis["time_in_bed_minutes"], 22.5)
        self.assertAlmostEqual(analysis["waso_minutes"], 2.5)
        self.assertAlmostEqual(analysis["total_sleep_time_minutes"], 20.0)
        self.assertEqual(analysis["number_of_awakenings"], 1)

    def test_fragmented_sequence_uses_best_available_sleep_window(self):
        sequence = (
            ["Wake"] * 8
            + ["N1"] * 6
            + ["Wake"] * 8
            + ["N1"] * 6
            + ["Wake"] * 8
        )

        analysis = analyze_sleep_sequence(
            sequence,
            epoch_duration_seconds=30,
            sustained_sleep_minutes=10,
            sustained_wake_minutes=10,
            recording_start_time=datetime(2026, 8, 18, 23, 50),
        )

        self.assertIsNotNone(analysis["sleep_onset"])
        self.assertIsNotNone(analysis["final_awakening"])
        self.assertGreater(analysis["total_sleep_time_minutes"], 0)
        self.assertGreater(analysis["time_in_bed_minutes"], 0)

    def test_suppress_short_false_wake_runs(self):
        sequence = ["N2", "N2", "Wake", "N2", "N2", "Wake", "Wake", "N2", "N2"]
        cleaned = suppress_short_false_wake_runs(sequence)

        self.assertEqual(cleaned[2], "N2")
        self.assertEqual(cleaned[5], "N2")
        self.assertEqual(cleaned[6], "N2")

    def test_wake_only_sequence_reports_no_reliable_sleep_window(self):
        analysis = analyze_sleep_sequence(
            ["Wake"] * 80,
            epoch_duration_seconds=30,
            sustained_sleep_minutes=10,
            sustained_wake_minutes=10,
            recording_start_time=datetime(2026, 8, 18, 23, 50),
        )

        self.assertIsNone(analysis["sleep_onset"])
        self.assertIsNone(analysis["final_awakening"])
        self.assertIsNone(analysis["sleep_midpoint"])
        self.assertIsNone(analysis["chronotype"])
        self.assertIn("No reliable sustained sleep window", analysis["interpretation"])


if __name__ == "__main__":
    unittest.main()

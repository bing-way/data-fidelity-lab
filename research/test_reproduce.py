"""Independent arithmetic checks for the three table replications."""
import itertools
import math
import unittest

if __package__:
    from . import reproduce
else:
    import reproduce


class TableChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = reproduce.reproduce()

    def test_star_amplitudes_and_influence(self):
        result = self.report["leavitt"]
        self.assertEqual(round(result["mean_amplitude_mag"], 1), 1.2)
        trial = result["bright"]["inverse_slope_omit_three"]
        self.assertEqual(trial["number_of_subsets"], math.comb(25, 3))
        self.assertEqual(trial["without_group"], trial["max"])
        self.assertEqual(trial["absolute_shift_at_least_as_large"], 1)

    def test_velocity_denominator_and_magnitude_range(self):
        result = self.report["hubble"]
        self.assertEqual(result["table2_absolute_mag"]["n"], 21)
        self.assertEqual(result["table2_absolute_mag"]["range"], round(17.6 - 12.8, 1))
        self.assertEqual(round(result["mean_corrected_velocity_kms"]), 745)
        self.assertEqual(round(result["group_k_at_published_1_4_mpc"], -1), 530)
        trial = result["raw_velocity_slope_omit_four"]
        self.assertEqual(trial["number_of_subsets"], math.comb(24, 4))
        rows = reproduce.read_table("hubble1", 24, {})
        for n, field in [(24, "full"), (20, "without_group")]:
            x, y, *_ = zip(*list(rows.values())[:n])
            xy = sum(a * b for a, b in zip(x, y))
            xx = sum(a * a for a in x)
            slope = (n * xy - sum(x) * sum(y)) / (n * xx - sum(x) ** 2)
            self.assertAlmostEqual(trial[field], slope, places=5)

    def test_method_means(self):
        result = self.report["freedman"]
        self.assertEqual(round(result["gibson"]["mean_mag"], 2), 18.45)
        self.assertEqual(round(result["gibson"]["sem"], 2), 0.06)
        self.assertEqual(round(result["westerlund"]["mean_mag"], 2), 18.46)

    def test_symmetric_interval_probability(self):
        observed = self.report["freedman"]["mixture_mass_69_to_75"]
        self.assertEqual(round(observed["absolute"] * 100, 2), 45.26)
        self.assertEqual(round(observed["percent"] * 100, 2), 53.60)

    def test_mixture_rounding_against_all_1024_corners_per_unit(self):
        # At each proposed lower bound the largest CDF should equal p.
        # At each proposed upper bound the smallest CDF should equal p.
        methods = reproduce.read_table("freedman12", 5, {})
        bounds = self.report["freedman"]["rounding_bounds"]
        for unit, intervals in bounds.items():
            options = []
            for h, e in methods.values():
                options.append([
                    (m, s if unit == "absolute" else s * m / 100)
                    for m in (h - 0.5, h + 0.5)
                    for s in (e - 0.5, e + 0.5)
                ])
            for side, extreme in (("lower", max), ("upper", min)):
                for p in (16, 50, 84):
                    x = intervals[side][f"p{p}"]
                    value = extreme(
                        sum(math.erfc((m - x) / (s * math.sqrt(2))) for m, s in corner) / 10
                        for corner in itertools.product(*options)
                    )
                    self.assertAlmostEqual(value, p / 100, places=6)
            self.assertGreater(intervals["lower"]["p84"], 78.9)


if __name__ == "__main__":
    unittest.main()

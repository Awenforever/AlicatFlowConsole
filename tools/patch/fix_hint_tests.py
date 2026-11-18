
from pathlib import Path
p = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tests\test_physics_and_tare.py")
t = p.read_text(encoding="utf-8")

t = t.replace('''    def test_hint_is_empty_when_not_flowing(self):
        self.assertEqual(
            physics_hint("CH4", 0.0, 0.0, 14.81, 18.2, 3.18, 500.0, 0.0), "")''',
'''    def test_hint_is_empty_when_not_flowing(self):
        self.assertEqual(
            physics_hint("CH4", 0.0, 0.0, 14.81, 18.2, 3.18, 500.0, 0.0),
            ("", False))''', 1)

t = t.replace('''    def test_hint_reports_reynolds_and_ratio_without_repeating_velocity(self):
        hint = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 3.18, 500.0, 1.12)
        self.assertIn("Re", hint)
        self.assertIn("实际/标况", hint)
        # The card already prints 估算流速 in its meta row.
        self.assertNotIn("流速", hint)''',
'''    def test_hint_reports_a_verdict_and_reynolds(self):
        hint, warning = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 3.18,
                                     500.0, 1.12)
        self.assertIn("标况", hint)
        self.assertIn("偏差", hint)
        self.assertFalse(warning)
        # The card already prints 估算流速 in its meta row.
        self.assertNotIn("流速", hint)''', 1)

t = t.replace('''    def test_ratio_is_named_after_the_units_it_converts(self):
        hint = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 3.18, 500.0, 1.12,
                            unit_pair="CCM/SCCM")
        self.assertIn("CCM/SCCM", hint)
        # Two readings are divided, so this one is measured, not derived.
        self.assertIn("实测", hint)''',
'''    def test_a_disagreement_names_both_sides(self):
        hint, warning = physics_hint("CH4", 500.0, 516.0, 14.81, 18.2, 3.18,
                                     500.0, 1.12, unit_pair="CCM/SCCM")
        self.assertTrue(warning)
        self.assertIn("不一致", hint)
        self.assertIn("CCM/SCCM", hint)
        self.assertIn("实测", hint)
        self.assertIn("推算", hint)''', 1)

t = t.replace('''    def test_agreement_between_measured_and_derived_stays_quiet(self):
        # CCM/SCCM = 0.945 measured, 0.945 predicted: no second number.
        hint = physics_hint("CH4", 500.0, 472.5, 14.81, 18.2, 3.18, 500.0, 0.8,
                            unit_pair="CCM/SCCM")
        self.assertIn("实测", hint)
        self.assertNotIn("推算", hint)''',
'''    def test_agreement_reports_a_verdict_not_two_numbers(self):
        hint, warning = physics_hint("CH4", 500.0, 472.5, 14.81, 18.2, 3.18,
                                     500.0, 0.8, unit_pair="CCM/SCCM")
        self.assertFalse(warning)
        self.assertIn("一致", hint)
        self.assertIn("偏差", hint)
        self.assertNotIn("推算", hint)''', 1)

t = t.replace('''    def test_disagreement_reveals_both_numbers(self):
        # A 25 C reference would make the meter report 516 CCM for 500 SCCM,
        # which is 9 % away from the 0 C prediction: both must be visible.
        hint = physics_hint("CH4", 500.0, 516.0, 14.81, 18.2, 3.18, 500.0, 0.8,
                            unit_pair="CCM/SCCM")
        self.assertIn("实测", hint)
        self.assertIn("推算", hint)''',
'''    def test_a_25c_reference_shows_up_as_an_inconsistency(self):
        # A 25 C reference makes the meter report 516 CCM for 500 SCCM, which
        # is 9 % away from the 0 C prediction: the verdict must say so and the
        # strip must be allowed to colour itself accordingly.
        hint, warning = physics_hint("CH4", 500.0, 516.0, 14.81, 18.2, 3.18,
                                     500.0, 0.8, unit_pair="CCM/SCCM")
        self.assertTrue(warning)
        self.assertIn("9.2%", hint)''', 1)

t = t.replace('''    def test_hint_mentions_the_missing_bore_only_alongside_real_numbers(self):
        hint = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 0.0, 500.0, None)
        self.assertIn("管径未配置", hint)
        self.assertIn("实际/标况", hint)''',
'''    def test_hint_mentions_the_missing_bore_only_alongside_real_numbers(self):
        hint, _ = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 0.0, 500.0, None)
        self.assertIn("管径未配置", hint)
        self.assertIn("标况", hint)''', 1)
p.write_text(t, encoding="utf-8")
print("tests rewritten for the verdict form")

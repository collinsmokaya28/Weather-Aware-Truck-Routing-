from django.test import SimpleTestCase

from routing.services.risk import (
    RiskLevel,
    apply_load_rules,
    assess_checkpoint_risk,
    classify_rain,
    classify_snow,
    classify_wind_base,
)


class RiskClassificationTests(SimpleTestCase):
    def test_wind_base_thresholds(self):
        self.assertEqual(classify_wind_base(0), RiskLevel.LOW)
        self.assertEqual(classify_wind_base(24.9), RiskLevel.LOW)
        self.assertEqual(classify_wind_base(25.0), RiskLevel.MODERATE)
        self.assertEqual(classify_wind_base(34.9), RiskLevel.MODERATE)
        self.assertEqual(classify_wind_base(35.0), RiskLevel.HIGH)
        self.assertEqual(classify_wind_base(44.9), RiskLevel.HIGH)
        self.assertEqual(classify_wind_base(45.0), RiskLevel.SEVERE)
        self.assertEqual(classify_wind_base(54.9), RiskLevel.SEVERE)
        self.assertEqual(classify_wind_base(55.0), RiskLevel.NO_TRAVEL)
        self.assertEqual(classify_wind_base(72.0), RiskLevel.NO_TRAVEL)

    def test_rain_thresholds(self):
        self.assertEqual(classify_rain(0.0), RiskLevel.LOW)
        self.assertEqual(classify_rain(0.09), RiskLevel.LOW)
        self.assertEqual(classify_rain(0.10), RiskLevel.MODERATE)
        self.assertEqual(classify_rain(0.24), RiskLevel.MODERATE)
        self.assertEqual(classify_rain(0.25), RiskLevel.HIGH)
        self.assertEqual(classify_rain(0.49), RiskLevel.HIGH)
        self.assertEqual(classify_rain(0.50), RiskLevel.SEVERE)
        self.assertEqual(classify_rain(1.00), RiskLevel.SEVERE)
        self.assertEqual(classify_rain(1.01), RiskLevel.NO_TRAVEL)

    def test_snow_thresholds(self):
        self.assertEqual(classify_snow(0.0), RiskLevel.LOW)
        self.assertEqual(classify_snow(0.49), RiskLevel.LOW)
        self.assertEqual(classify_snow(0.5), RiskLevel.MODERATE)
        self.assertEqual(classify_snow(0.99), RiskLevel.MODERATE)
        self.assertEqual(classify_snow(1.0), RiskLevel.HIGH)
        self.assertEqual(classify_snow(1.99), RiskLevel.HIGH)
        self.assertEqual(classify_snow(2.0), RiskLevel.SEVERE)
        self.assertEqual(classify_snow(3.0), RiskLevel.SEVERE)
        self.assertEqual(classify_snow(3.01), RiskLevel.NO_TRAVEL)

    def test_load_weight_escalation_boundaries(self):
        level, rule = apply_load_rules(45.0, 30000.0)
        self.assertEqual(level, RiskLevel.SEVERE)
        self.assertIsNone(rule)

        level, rule = apply_load_rules(45.0, 30001.0)
        self.assertEqual(level, RiskLevel.NO_TRAVEL)
        self.assertIsNotNone(rule)

        level, rule = apply_load_rules(35.0, 40000.0)
        self.assertEqual(level, RiskLevel.HIGH)
        self.assertIsNone(rule)

        level, rule = apply_load_rules(35.0, 40001.0)
        self.assertEqual(level, RiskLevel.SEVERE)
        self.assertIsNotNone(rule)

        level, rule = apply_load_rules(55.0, 0.0)
        self.assertEqual(level, RiskLevel.NO_TRAVEL)
        self.assertIsNotNone(rule)

    def test_assess_checkpoint_combines_worst_hazard_and_load_rule(self):
        assessment = assess_checkpoint_risk(
            wind_mph=38.0,
            rain_in_hr=0.05,
            snow_in_hr=0.2,
            load_weight_lbs=44000.0,
        )
        self.assertEqual(assessment.level, RiskLevel.SEVERE)
        self.assertEqual(assessment.wind_base_level, RiskLevel.HIGH)
        self.assertEqual(assessment.wind_effective_level, RiskLevel.SEVERE)
        self.assertIsNotNone(assessment.load_rule_applied)

        rain_dominant = assess_checkpoint_risk(
            wind_mph=15.0,
            rain_in_hr=1.25,
            snow_in_hr=0.0,
            load_weight_lbs=20000.0,
        )
        self.assertEqual(rain_dominant.level, RiskLevel.NO_TRAVEL)
        self.assertEqual(rain_dominant.rain_level, RiskLevel.NO_TRAVEL)

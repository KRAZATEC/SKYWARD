"""Dependency-light behavioral tests for deterministic simulation and rules."""

import unittest
from datetime import datetime, timedelta, timezone

from app.agents.context_manager import ContextManager
from app.alerts.engine import AlertRuleEngine
from app.simulation.engine import SimulationEngine


class SimulationDomainTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = SimulationEngine(seed=17)
        self.start_time = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)

    def run_scenario(self, scenario: str, ticks: int = 12, start=None):
        context = ContextManager()
        rules = AlertRuleEngine()
        findings = []
        start_time = start or self.start_time
        for index in range(ticks):
            observation = self.engine.next_observation(
                scenario,
                index,
                start_time + timedelta(seconds=index * 2),
            )
            frame_id = f"{scenario}-{index}"
            snapshot = context.update(observation, frame_id)
            findings.extend(rules.evaluate(observation, snapshot, frame_id))
        return findings

    def test_scenario_replay_is_reproducible(self) -> None:
        timestamp = self.start_time
        first = self.engine.next_observation("loitering", 3, timestamp)
        replay = self.engine.next_observation("loitering", 3, timestamp)
        self.assertEqual(first, replay)
        self.assertEqual(first.timestamp.tzinfo, timezone.utc)

    def test_normal_monitoring_does_not_create_alerts(self) -> None:
        self.assertEqual(self.run_scenario("normal"), [])

    def test_person_passing_through_does_not_trigger_loitering(self) -> None:
        self.assertEqual(self.run_scenario("person_passing"), [])

    def test_loitering_requires_temporal_evidence_and_deduplicates(self) -> None:
        findings = self.run_scenario("loitering")
        loitering = [item for item in findings if item.rule_triggered == "person_loitering"]
        self.assertEqual(len(loitering), 1)
        self.assertGreaterEqual(
            loitering[0].supporting_evidence["consecutive_observations"],
            3,
        )
        self.assertGreaterEqual(loitering[0].supporting_evidence["dwell_seconds"], 4)
        self.assertGreaterEqual(len(loitering[0].related_frame_ids), 3)

    def test_repeated_vehicle_requires_multiple_separate_appearances(self) -> None:
        findings = self.run_scenario("repeated_vehicle", ticks=12)
        repeated = [
            item
            for item in findings
            if item.rule_triggered == "repeated_vehicle_appearances"
        ]
        self.assertEqual(len(repeated), 1)
        self.assertEqual(repeated[0].supporting_evidence["appearance_count"], 3)

    def test_restricted_entry_requires_two_observations(self) -> None:
        findings = self.run_scenario("restricted_entry")
        restricted = [
            item
            for item in findings
            if item.rule_triggered == "restricted_zone_entry"
        ]
        self.assertEqual(len(restricted), 1)
        self.assertEqual(
            restricted[0].supporting_evidence["consecutive_observations"],
            2,
        )

    def test_night_restricted_entry_has_critical_rule(self) -> None:
        night = datetime(2026, 12, 3, 1, 0, tzinfo=timezone.utc)
        findings = self.run_scenario("restricted_entry", start=night)
        self.assertIn("night_time_intrusion", [item.rule_triggered for item in findings])

    def test_telemetry_anomaly_requires_consecutive_samples(self) -> None:
        findings = self.run_scenario("telemetry_anomaly")
        altitude = [
            item
            for item in findings
            if item.rule_triggered == "unexpected_drone_altitude"
        ]
        self.assertEqual(len(altitude), 1)
        self.assertGreaterEqual(
            altitude[0].supporting_evidence["consecutive_anomalous_observations"],
            2,
        )


if __name__ == "__main__":
    unittest.main()

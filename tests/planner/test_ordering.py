"""Migration order (planner part 2).  python3 -m unittest tests.planner.test_ordering -v"""
import json
import unittest
from pathlib import Path

from planner.architecture.config import PlannerConfig
from planner.architecture.draft import make_draft
from planner.kb import FixtureKb, Program
from planner.ordering import MigrationOrder, make_order, render_order

FIXTURE = Path(__file__).parent / "fixtures" / "estate.json"


class StubKb:
    """Just enough KnowledgeSource for ordering: programs with calls."""

    def __init__(self, calls: dict[str, list[str]]):
        self._programs = [Program(p, f"{p}.cbl", 10, "batch", 1.0, calls=tuple(c)) for p, c in calls.items()]

    def programs(self):
        return list(self._programs)

    def kb_version(self):
        return "stub"


class FakePlan:
    """module_of + layout, as make_order uses them."""

    def __init__(self, modules: dict[str, list[str]]):
        from planner.architecture.plan import ArchitecturePlan, Assignment, Module
        self.plan = ArchitecturePlan(modules=[Module(m, m.lower(), "", "domain", [Assignment(p, 1.0) for p in ps])
                                              for m, ps in modules.items()],
                                     layout={m: f"src/main/java/app/{m.lower()}/" for m in modules})


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.kb = FixtureKb(FIXTURE)
        self.plan, _ = make_draft(self.kb, PlannerConfig())
        self.order = make_order(self.plan, self.kb)

    def wp(self, program):
        return next(w for w in self.order.packages if program in w.programs)

    def test_every_program_in_exactly_one_package(self):
        progs = [p for w in self.order.packages for p in w.programs]
        self.assertEqual(sorted(progs), sorted(self.plan.program_ids()))

    def test_callees_come_first(self):
        for w in self.order.packages:
            for d in w.depends_on:
                dep = next(x for x in self.order.packages if x.id == d)
                self.assertLess(dep.wave, w.wave, f"{w.id} depends on {d}")
        self.assertEqual(self.wp("DATEFMT").wave, 1)
        self.assertEqual(self.wp("ERRHNDL").wave, 1)
        self.assertEqual(self.wp("ACCTUPDT").wave, 2)
        self.assertIn(self.wp("DATEFMT").id, self.wp("ACCTUPDT").depends_on)

    def test_package_and_module_from_plan(self):
        w = self.wp("TRANPOST")
        self.assertEqual(w.module, self.plan.module_of("TRANPOST").id)
        self.assertTrue(w.package.startswith("app."))
        self.assertEqual(self.order.modules[w.module], sorted(x.id for x in self.order.packages if x.module == w.module))

    def test_waves_list_packages(self):
        flat = [x for wave in self.order.waves for x in wave]
        self.assertEqual(sorted(flat), sorted(w.id for w in self.order.packages if w.status == "planned"))

    def test_cycle_becomes_one_package(self):
        kb = StubKb({"A": ["B"], "B": ["A", "C"], "C": [], "D": ["A"]})
        order = make_order(FakePlan({"M": ["A", "B", "C", "D"]}).plan, kb)
        ab = next(w for w in order.packages if "A" in w.programs)
        self.assertEqual(sorted(ab.programs), ["A", "B"])
        self.assertEqual([w.wave for w in order.packages if w.programs == ["C"]], [1])
        self.assertEqual(ab.wave, 2)
        self.assertEqual(next(w for w in order.packages if w.programs == ["D"]).wave, 3)

    def test_everything_is_migrated_unverifiable_goes_to_tests_lane(self):
        kb = StubKb({"A": ["SQLPGM"], "SQLPGM": [], "B": [], "C": ["A"]})
        order = make_order(FakePlan({"M": ["A", "SQLPGM", "B", "C"]}).plan, kb, scope={"SQLPGM": "uses EXEC SQL"})
        w = {x.programs[0]: x for x in order.packages}
        self.assertTrue(all(x.status == "planned" for x in order.packages))
        self.assertEqual((w["SQLPGM"].lane, w["SQLPGM"].lane_reason), ("tests", "uses EXEC SQL"))
        self.assertEqual(w["A"].lane, "tests")                 # its callee cannot run in the oracle
        self.assertIn("SQLPGM", w["A"].lane_reason)
        self.assertEqual(w["C"].lane, "tests")                 # transitively
        self.assertEqual((w["B"].lane, w["B"].lane_reason), ("verified", ""))
        self.assertEqual((w["SQLPGM"].wave, w["A"].wave, w["C"].wave), (1, 2, 3))  # still callees first
        self.assertIn("WP-A", [x for wave in order.waves for x in wave])

    def test_call_outside_estate_goes_to_tests_lane(self):
        kb = StubKb({"A": ["EXTERNAL"], "B": []})
        order = make_order(FakePlan({"M": ["A", "B"]}).plan, kb)
        a = next(w for w in order.packages if w.programs == ["A"])
        self.assertEqual((a.status, a.lane, a.wave), ("planned", "tests", 1))
        self.assertIn("EXTERNAL", a.lane_reason)

    def test_round_trip_and_render(self):
        d = json.loads(json.dumps(self.order.to_dict()))
        self.assertEqual(MigrationOrder.from_dict(d), self.order)
        md = render_order(self.order)
        self.assertIn("Wave 1", md)
        self.assertIn("DATEFMT", md)

    def test_deterministic(self):
        self.assertEqual(make_order(self.plan, self.kb).to_dict(), self.order.to_dict())


if __name__ == "__main__":
    unittest.main()

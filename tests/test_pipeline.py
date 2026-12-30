import unittest
from copy import deepcopy
from pathlib import Path

from recommendations.scoring import suggestions
from services.graph import projection
from services.openalex import abstract, check_bundle, normalize, read_bundle

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tables = read_bundle(DEMO)

    def test_demo_and_internal_citation_direction(self):
        check_bundle(self.tables)
        nodes, links = projection(self.tables)
        self.assertEqual(len(nodes["Publication"]), 6)
        self.assertEqual(len(links["CITES"]), 8)
        self.assertIn(("demo-p4","demo-p1"), links["CITES"])
        self.assertNotIn("demo-externe", nodes["Publication"])
        self.assertEqual(projection(self.tables), (nodes, links))

    def test_withdrawal_and_author_removal(self):
        paper = self.tables["publications"][0]
        paper["authors"].pop()
        nodes, links = projection(self.tables)
        self.assertNotIn(("demo-r2","demo-p1"), links["AUTHORED"])
        self.assertIn("demo-r2", nodes["Researcher"])
        paper["status"] = "pending"
        nodes, links = projection(self.tables)
        self.assertNotIn("demo-p1", nodes["Publication"])
        self.assertFalse(any("demo-p1" in pair for pair in links["CITES"]))

    def test_references_and_duplicates(self):
        self.tables["publications"][0]["venue_id"] = "inconnue"
        with self.assertRaises(ValueError):
            check_bundle(self.tables)
        self.tables["publications"].append(deepcopy(self.tables["publications"][0]))
        with self.assertRaisesRegex(ValueError, "dupliqué"):
            check_bundle(self.tables)

    def test_openalex_normalization(self):
        self.assertEqual(abstract({"un":[0,2],"exemple":[1]}), "un exemple un")
        work = {"id":"https://openalex.org/W1","title":"Exemple","doi":"https://doi.org/10.1/ABC",
                "authorships":[],"publication_year":2020}
        tables = normalize([work,work])
        check_bundle(tables)
        self.assertEqual(len(tables["publications"]), 1)
        self.assertIsNone(tables["publications"][0]["abstract"])
        self.assertEqual(tables["publications"][0]["doi"], "10.1/abc")

    def test_recommendations_exclude_previous_collaborators(self):
        rows = suggestions("demo-r1", self.tables["publications"])
        self.assertTrue(rows)
        self.assertFalse({"demo-r1","demo-r2"} & {r["id"] for r in rows})
        self.assertEqual(rows, sorted(rows, key=lambda r:(-r["score"],r["id"])))
        self.assertEqual(suggestions("inconnu", self.tables["publications"]), [])

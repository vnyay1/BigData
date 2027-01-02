import unittest
from copy import deepcopy
from pathlib import Path

from neo4j_layer.schema import CONSTRAINTS, INDEXES
from recommendations.scoring import graph_suggestions, suggestions
from services.algorithms import build_graph_models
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

    def test_graph_projection_contains_assignment_properties(self):
        nodes, links = projection(self.tables)
        publication = nodes["Publication"]["demo-p1"]
        self.assertIn("citation_count", publication)
        self.assertIn("abstract", publication)
        self.assertIn("doi", publication)
        self.assertIn("INTERESTED_IN", links)
        self.assertIn("WORKS_IN", links)
        self.assertIn("PUBLISHED_IN", links)

    def test_schema_defines_all_business_constraints_and_search_indexes(self):
        identifiers = ("Researcher", "Publication", "Venue", "Field", "Institution")
        for label in identifiers:
            self.assertTrue(any(f"FOR (n:{label}) REQUIRE n." in statement
                                for statement in CONSTRAINTS))
        self.assertGreaterEqual(len(INDEXES), 7)

    def test_pagerank_ranks_cited_publication_higher_than_citation_count_only(self):
        citation_edges = [("p1", "p3"), ("p2", "p3"), ("p3", "p4")]
        citations, ranks, _, _, _ = build_graph_models(citation_edges, [])
        self.assertEqual(set(citations.nodes), {"p1", "p2", "p3", "p4"})
        self.assertGreater(ranks["p3"], ranks["p1"])
        self.assertGreater(ranks["p3"], ranks["p2"])
        self.assertGreater(ranks["p4"], ranks["p1"])
        self.assertEqual(citations.in_degree("p3"), 2)

    def test_louvain_builds_weighted_coauthor_communities(self):
        authorships = [["r1", "r2"], ["r1", "r2"], ["r3", "r4"]]
        _, _, authors, groups, modularity = build_graph_models([], authorships)
        self.assertEqual(authors["r1"]["r2"]["weight"], 2)
        self.assertEqual(len(groups), 2)
        self.assertGreaterEqual(modularity, 0)

    def test_graph_recommendation_uses_common_collaborators(self):
        papers = [
            {"authors": [{"researcher_id": "r1"}, {"researcher_id": "r2"}],
             "field_ids": [], "keywords": []},
            {"authors": [{"researcher_id": "r2"}, {"researcher_id": "r3"}],
             "field_ids": [], "keywords": []},
            {"authors": [{"researcher_id": "r1"}, {"researcher_id": "r4"}],
             "field_ids": [], "keywords": []},
        ]
        rows = graph_suggestions("r3", papers)
        self.assertTrue(rows)
        self.assertEqual(rows[0]["id"], "r1")
        self.assertEqual(rows[0]["common_collaborators"], ["r2"])

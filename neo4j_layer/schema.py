from database.connections import graph


CONSTRAINTS = (
    "CREATE CONSTRAINT researcher_id_unique IF NOT EXISTS "
    "FOR (n:Researcher) REQUIRE n.researcher_id IS UNIQUE",
    "CREATE CONSTRAINT publication_id_unique IF NOT EXISTS "
    "FOR (n:Publication) REQUIRE n.publication_id IS UNIQUE",
    "CREATE CONSTRAINT venue_id_unique IF NOT EXISTS "
    "FOR (n:Venue) REQUIRE n.venue_id IS UNIQUE",
    "CREATE CONSTRAINT field_id_unique IF NOT EXISTS "
    "FOR (n:Field) REQUIRE n.field_id IS UNIQUE",
    "CREATE CONSTRAINT institution_id_unique IF NOT EXISTS "
    "FOR (n:Institution) REQUIRE n.institution_id IS UNIQUE",
)

INDEXES = (
    "CREATE INDEX researcher_name_idx IF NOT EXISTS "
    "FOR (n:Researcher) ON (n.name)",
    "CREATE INDEX publication_title_idx IF NOT EXISTS "
    "FOR (n:Publication) ON (n.title)",
    "CREATE INDEX publication_year_idx IF NOT EXISTS "
    "FOR (n:Publication) ON (n.year)",
    "CREATE INDEX publication_citation_count_idx IF NOT EXISTS "
    "FOR (n:Publication) ON (n.citation_count)",
    "CREATE INDEX venue_name_idx IF NOT EXISTS "
    "FOR (n:Venue) ON (n.name)",
    "CREATE INDEX field_name_idx IF NOT EXISTS "
    "FOR (n:Field) ON (n.name)",
    "CREATE INDEX institution_name_idx IF NOT EXISTS "
    "FOR (n:Institution) ON (n.name)",
)


def create_schema(session=None):
    owns_session = session is None
    if owns_session:
        session = graph().session()
    try:
        for statement in (*CONSTRAINTS, *INDEXES):
            session.run(statement).consume()
    finally:
        if owns_session:
            session.close()


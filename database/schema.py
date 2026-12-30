from database.connections import mongo

IDS = dict(researchers="researcher_id", fields="field_id", venues="venue_id", publications="publication_id")
STRING = {"bsonType": "string", "minLength": 1}
TEXT = {"bsonType": ["string", "null"]}
INTEGER = {"bsonType": "int"}


def array(item):
    return {"bsonType": "array", "items": item}


def document(required, **properties):
    return {"bsonType": "object", "required": required.split(), "properties": properties}


STRINGS = array(STRING)
AFFILIATIONS = array(document("institution_id name", institution_id=STRING, name=STRING))
SIGNATURES = array(document("researcher_id name position", researcher_id=STRING, name=STRING, position=INTEGER))
SCHEMAS = {
    "publications": document("publication_id title authors field_ids references keywords status source",
        publication_id=STRING, title=STRING, abstract=TEXT, year={"bsonType": ["int", "null"]},
        doi=TEXT, authors=SIGNATURES, field_ids=STRINGS, references=STRINGS, keywords=STRINGS,
        venue_id=TEXT, source=STRING, owner_id=INTEGER, cited_by_count=INTEGER,
        status={"enum": ["pending", "approved", "rejected"]}),
    "researchers": document("researcher_id name affiliations field_ids", researcher_id=STRING,
        name=STRING, affiliations=AFFILIATIONS, field_ids=STRINGS, biography=TEXT, orcid=TEXT, user_id=INTEGER),
    "venues": document("venue_id name", venue_id=STRING, name=STRING, type=TEXT, publisher=TEXT, issn=STRINGS, website=TEXT),
    "fields": document("field_id name", field_id=STRING, name=STRING, description=TEXT, parent_id=TEXT),
}


def init_catalog():
    db = mongo()
    existing = db.list_collection_names()
    for name, schema in SCHEMAS.items():
        validator = {"$jsonSchema": schema}
        if name in existing:
            db.command("collMod", name, validator=validator)
        else:
            db.create_collection(name, validator=validator)
        db[name].create_index(IDS[name], unique=True)
    db.publications.create_index("doi", unique=True, partialFilterExpression={"doi": {"$type": "string"}})
    db.publications.create_index([("year", 1), ("field_ids", 1)])
    db.publications.create_index([("title", "text")])
    db.publications.create_index("authors.researcher_id")
    db.researchers.create_index("user_id", unique=True, sparse=True)

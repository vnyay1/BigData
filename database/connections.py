import os
from functools import lru_cache


@lru_cache
def mongo():
    from pymongo import MongoClient
    return MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"),
                       serverSelectionTimeoutMS=5000)["science"]


@lru_cache
def graph():
    from neo4j import GraphDatabase
    return GraphDatabase.driver(os.getenv("NEO4J_URI", "bolt://localhost:7687"),
                                auth=("neo4j", os.environ["NEO4J_PASSWORD"]))

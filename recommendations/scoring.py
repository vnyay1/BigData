from collections import defaultdict


def suggestions(researcher_id, papers):
    profiles = defaultdict(lambda: [set(), set(), set()])
    for p in papers:
        authors = {a["researcher_id"] for a in p["authors"]}
        for rid in authors:
            themes, words, peers = profiles[rid]
            themes.update(p["field_ids"])
            words.update(w.casefold() for w in p["keywords"])
            peers.update(authors - {rid})
    if researcher_id not in profiles:
        return []
    target = profiles[researcher_id]
    rows = []
    for rid, profile in profiles.items():
        if rid == researcher_id or rid in target[2]:
            continue
        shared = [a & b for a, b in zip(target, profile)]
        scores = [len(common) / max(1, len(a | b)) for common, a, b in zip(shared, target, profile)]
        score = sum(w * s for w, s in zip((0.5, 0.3, 0.2), scores))
        if score:
            rows.append(dict(id=rid, score=score, thematic=scores[0], themes=sorted(shared[0]),
                             keywords=sorted(shared[1]), peers=sorted(shared[2])))
    return sorted(rows, key=lambda row: (-row["score"], row["id"]))

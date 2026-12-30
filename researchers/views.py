import re
from django import forms
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render

from accounts.views import profile_for
from database.connections import graph, mongo
from recommendations.scoring import suggestions


def directory(request):
    query = {}
    for param, field in [("q","name"), ("institution","affiliations.name")]:
        if term := request.GET.get(param, "").strip():
            query[field] = {"$regex":re.escape(term), "$options":"i"}
    if fid := request.GET.get("field"):
        query["field_ids"] = fid
    db = mongo()
    return render(request, "people.html", dict(people=db.researchers.find(query).sort("name"), fields=db.fields.find().sort("name")))


def profile(request, rid):
    db = mongo()
    r = db.researchers.find_one({"researcher_id": rid})
    if not r:
        raise Http404
    papers = list(db.publications.find({"status":"approved", "authors.researcher_id":rid}))
    peers = {a["researcher_id"]: a["name"] for p in papers for a in p["authors"] if a["researcher_id"] != rid}
    return render(request, "profile.html", dict(r=r, papers=papers, peers=peers, fields=db.fields.find({"field_id":{"$in":r["field_ids"]}})))


class ProfileForm(forms.Form):
    name = forms.CharField(label="Nom", max_length=250)
    biography = forms.CharField(label="Biographie", required=False, widget=forms.Textarea)
    field_ids = forms.MultipleChoiceField(label="Domaines", required=False)


@login_required
def edit(request):
    r = profile_for(request.user)
    form = ProfileForm(request.POST if request.method == "POST" else None, initial=r)
    form.fields["field_ids"].choices = [(f["field_id"], f["name"]) for f in mongo().fields.find().sort("name")]
    if request.method == "POST" and form.is_valid():
        mongo().researchers.update_one({"user_id":request.user.pk}, {"$set":form.cleaned_data})
        return redirect("profile", rid=r["researcher_id"])
    return render(request, "form.html", dict(title="Mon profil", form=form))


@login_required
def my_partners(request):
    return redirect("partners", rid=profile_for(request.user)["researcher_id"])


def partners(request, rid):
    db = mongo()
    researcher = db.researchers.find_one({"researcher_id":rid})
    if not researcher:
        raise Http404
    with graph().session() as session:
        papers = session.run(
            "MATCH (p:Publication)<-[:AUTHORED]-(a:Researcher) "
            "WITH p, collect({researcher_id:a.researcher_id}) AS authors "
            "OPTIONAL MATCH (p)-[:BELONGS_TO]->(f:Field) "
            "RETURN authors, coalesce(p.keywords, []) AS keywords, collect(DISTINCT f.field_id) AS field_ids"
        )
        rows = suggestions(rid, papers)
    names = {r["researcher_id"]:r["name"] for r in db.researchers.find({}, {"name":1,"researcher_id":1})}
    fields = {f["field_id"]:f["name"] for f in db.fields.find()}
    for row in rows:
        row["name"] = names.get(row["id"], row["id"])
        row["themes"] = [fields.get(f,f) for f in row["themes"]]
        row["peers"] = [names.get(r,r) for r in row["peers"]]
    if request.GET.get("tri") == "themes":
        rows.sort(key=lambda r: -r["thematic"])
    return render(request, "partners.html", dict(r=researcher, rows=rows[:20]))

from uuid import uuid4
from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.views import profile_for
from database.connections import mongo


def explorer(request):
    db = mongo()
    query = {"status": "approved"}
    if term := request.GET.get("q", "").strip():
        query["$text"] = {"$search": term}
    if (year := request.GET.get("year", "")).isascii() and year.isdigit() and len(year) <= 4:
        query["year"] = int(year)
    if field := request.GET.get("field"):
        query["field_ids"] = field
    ordering = "cited_by_count" if request.GET.get("sort") == "citations" else "year"
    count = db.publications.count_documents(query)
    page = Paginator(range(count), 20).get_page(request.GET.get("page"))
    rows = db.publications.find(query).sort([(ordering, -1), ("publication_id", 1)]).skip((page.number-1)*20).limit(20)
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "papers.html", dict(title="Explorer les publications", rows=rows, page=page,
                  params=params.urlencode(), fields=db.fields.find().sort("name"), search=True))


def detail(request, pid):
    db = mongo()
    paper = db.publications.find_one({"publication_id": pid})
    if not paper or (paper["status"] != "approved" and not (request.user.is_staff or
            request.user.is_authenticated and paper.get("owner_id") == request.user.pk)):
        raise Http404
    return render(request, "paper.html", dict(p=paper, cited=db.publications.find({"status":"approved","references":pid}),
                  internal=db.publications.find({"status":"approved","publication_id":{"$in":paper["references"]}})))


class PaperForm(forms.Form):
    title = forms.CharField(label="Titre", max_length=500)
    abstract = forms.CharField(label="Résumé", widget=forms.Textarea, required=False)
    year = forms.IntegerField(label="Année", min_value=1, max_value=9999)
    keywords = forms.CharField(label="Mots-clés séparés par des virgules", required=False)
    fields = forms.MultipleChoiceField(label="Thématiques", required=False)
    authors = forms.MultipleChoiceField(label="Coauteurs", required=False)
    venue = forms.ChoiceField(label="Lieu de publication", required=False)
    references = forms.CharField(label="Identifiants des références séparés par des virgules", required=False)


@login_required
def edit(request, pid=None):
    db = mongo()
    owner = profile_for(request.user)
    selector = {"publication_id": pid, "owner_id": request.user.pk, "source": "local"}
    paper = db.publications.find_one(selector) if pid else {}
    if paper is None:
        raise Http404
    initial = {**paper, "keywords": ", ".join(paper.get("keywords", [])), "fields": paper.get("field_ids", []),
               "references": ", ".join(paper.get("references", [])), "venue": paper.get("venue_id"),
               "authors": [a["researcher_id"] for a in paper.get("authors", [])]}
    form = PaperForm(request.POST if request.method == "POST" else None, initial=initial)
    form.fields["fields"].choices = [(r["field_id"], r["name"]) for r in db.fields.find().sort("name")]
    peers = {r["researcher_id"]: r["name"] for r in db.researchers.find({"researcher_id":{"$ne":owner["researcher_id"]}}).sort("name")}
    form.fields["authors"].choices = list(peers.items())
    form.fields["venue"].choices = [("", "—")] + [(r["venue_id"], r["name"]) for r in db.venues.find().sort("name")]
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        names = [(owner["researcher_id"], owner["name"])] + [(r, peers[r]) for r in d["authors"]]
        def items(key):
            return list(dict.fromkeys(x.strip() for x in d[key].split(",") if x.strip()))
        values = dict(title=d["title"], abstract=d["abstract"] or None, year=d["year"], keywords=items("keywords"),
                      field_ids=d["fields"], references=items("references"), venue_id=d["venue"] or None,
                      authors=[dict(researcher_id=r, name=n, position=i) for i,(r,n) in enumerate(names, 1)], status="pending")
        if pid:
            if not db.publications.update_one(selector, {"$set":values}).matched_count:
                raise Http404
        else:
            db.publications.insert_one(dict(values, source="local", publication_id="local-p-"+uuid4().hex, owner_id=request.user.pk))
        return redirect("mine")
    return render(request, "form.html", dict(title="Contribution", form=form))


@login_required
def mine(request):
    return render(request, "papers.html", dict(title="Mes publications", mine=True,
                  rows=mongo().publications.find({"owner_id":request.user.pk, "source":"local"}).sort("title")))


@login_required
@require_POST
def delete(request, pid):
    result = mongo().publications.delete_one({"publication_id":pid, "owner_id":request.user.pk, "source":"local"})
    if not result.deleted_count:
        raise Http404
    return redirect("mine")

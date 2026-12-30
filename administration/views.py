from django import forms
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from database.connections import mongo
from database.schema import IDS
from services.graph import catalog
from services.openalex import check_bundle


class DocumentForm(forms.Form):
    document = forms.JSONField(label="Document JSON", widget=forms.Textarea(attrs={"rows":18}))


@staff_member_required
def listing(request, name="publications"):
    if name not in IDS:
        raise Http404
    key = IDS[name]
    rows = [dict(id=r[key], name=r.get("title") or r.get("name"), status=r.get("status"))
            for r in mongo()[name].find().sort(key)]
    return render(request, "catalog.html", dict(collection=name, collections=IDS, rows=rows))


@staff_member_required
def edit(request, name, identifier=None):
    if name not in IDS:
        raise Http404
    key = IDS[name]
    collection = mongo()[name]
    row = collection.find_one({key:identifier}, {"_id":0}) if identifier else {}
    if row is None:
        raise Http404
    form = DocumentForm(request.POST if request.method == "POST" else None, initial={"document":row})
    if request.method == "POST" and form.is_valid():
        from pymongo.errors import WriteError
        value = form.cleaned_data["document"]
        try:
            if not isinstance(value,dict) or not isinstance(value.get(key),str) or "_id" in value:
                raise ValueError(f"Fournir un objet avec un identifiant texte {key}.")
            if identifier and value[key] != identifier:
                raise ValueError("Conserver l’identifiant du document.")
            if value.get("doi"):
                value["doi"] = value["doi"].strip().lower().removeprefix("https://doi.org/") or None
            tables = catalog()
            tables[name] = [r for r in tables[name] if r[key] != identifier] + [value]
            check_bundle(tables)
            if identifier:
                collection.replace_one({key:identifier}, value)
            else:
                collection.insert_one(value)
        except (ValueError, KeyError, TypeError, WriteError) as exc:
            form.add_error("document", str(exc))
        else:
            return redirect("catalog", name=name)
    return render(request, "form.html", dict(title=f"Catalogue · {name}", form=form))


@staff_member_required
@require_POST
def remove(request, name, identifier):
    if name not in IDS:
        raise Http404
    tables = catalog()
    tables[name] = [r for r in tables[name] if r[IDS[name]] != identifier]
    try:
        check_bundle(tables)
    except ValueError:
        messages.error(request, "Cette fiche est référencée. Modifier les notices associées avant la suppression.")
    else:
        mongo()[name].delete_one({IDS[name]:identifier})
    return redirect("catalog", name=name)


@staff_member_required
@require_POST
def moderate(request, pid):
    status = request.POST.get("status")
    if status not in ("approved","rejected"):
        raise Http404
    mongo().publications.update_one({"publication_id":pid, "status":"pending"}, {"$set":{"status":status}})
    return redirect("catalog", name="publications")

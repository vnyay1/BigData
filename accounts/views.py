from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render

from database.connections import mongo


def profile_for(user):
    return mongo().researchers.find_one_and_update({"user_id": user.pk}, {"$setOnInsert": {
        "researcher_id": f"local-r-{user.pk}", "name": user.get_username(), "affiliations": [], "field_ids": []}},
        upsert=True, return_document=True)


def register(request):
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        profile_for(user)
        login(request, user)
        return redirect("dashboard")
    return render(request, "form.html", {"title": "Créer un compte", "form": form})

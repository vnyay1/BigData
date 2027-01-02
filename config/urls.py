from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import path

from accounts.views import register
from administration import views as administration
from analytics.views import citation_network, communities
from dashboard.views import dashboard, health, landing
from publications import views as papers
from researchers import views as people

urlpatterns = [
    path("", landing, name="landing"), path("tableau-de-bord/", dashboard, name="dashboard"),
    path("sante/", health),
    path("connexion/", auth.LoginView.as_view(template_name="form.html", extra_context={"title":"Connexion"}), name="login"),
    path("deconnexion/", auth.LogoutView.as_view(), name="logout"), path("inscription/", register, name="register"),
    path("publications/", papers.explorer, name="explore"), path("publications/<str:pid>/", papers.detail, name="paper"),
    path("contributions/", papers.mine, name="mine"), path("contributions/nouvelle/", papers.edit, name="create"),
    path("contributions/<str:pid>/modifier/", papers.edit, name="edit"),
    path("contributions/<str:pid>/supprimer/", papers.delete, name="delete"),
    path("chercheurs/", people.directory, name="directory"), path("chercheurs/<str:rid>/", people.profile, name="profile"),
    path("mon-profil/", people.edit, name="profile_edit"), path("chercheurs/<str:rid>/partenaires/", people.partners, name="partners"),
    path("mes-recommandations/", people.my_partners, name="my_partners"),
    path("communautes/", communities, name="communities"),
    path("citations/", citation_network, name="citation_network"),
    path("admin/", admin.site.urls),
    path("catalogue/<str:name>/", administration.listing, name="catalog"),
    path("catalogue/<str:name>/ajouter/", administration.edit, name="admin_create"),
    path("catalogue/<str:name>/<str:identifier>/modifier/", administration.edit, name="admin_edit"),
    path("catalogue/<str:name>/<str:identifier>/supprimer/", administration.remove, name="admin_delete"),
    path("moderation/<str:pid>/", administration.moderate, name="moderate"),
]

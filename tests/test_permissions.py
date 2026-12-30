from types import SimpleNamespace
from unittest.mock import patch

from django.http import Http404
from django.test import RequestFactory, SimpleTestCase

from publications.views import delete, detail, edit


class ContributionTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().post("/")
        self.request.user = SimpleNamespace(pk=2, is_authenticated=True, is_staff=False)

    @patch("publications.views.mongo")
    def test_other_users_pending_paper_is_private(self, mongo):
        mongo.return_value.publications.find_one.return_value = {"status":"pending","owner_id":1}
        with self.assertRaises(Http404):
            detail(self.request, "local-p1")

    @patch("publications.views.profile_for")
    @patch("publications.views.mongo")
    def test_edit_requires_owner_and_local_source(self, mongo, profile):
        mongo.return_value.publications.find_one.return_value = None
        with self.assertRaises(Http404):
            edit(self.request, "W1")
        mongo.return_value.publications.find_one.assert_called_once_with(
            {"publication_id":"W1", "owner_id":2, "source":"local"})

    @patch("publications.views.mongo")
    def test_delete_is_scoped_to_owner_and_source(self, mongo):
        collection = mongo.return_value.publications
        collection.delete_one.return_value.deleted_count = 0
        with self.assertRaises(Http404):
            delete(self.request, "local-p1")
        collection.delete_one.assert_called_once_with({"publication_id":"local-p1","owner_id":2,"source":"local"})

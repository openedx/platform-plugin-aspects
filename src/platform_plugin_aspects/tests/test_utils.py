"""
Test utils.
"""

from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase
from requests.exceptions import HTTPError

from platform_plugin_aspects.utils import (
    create_xapi_actor_ids,
    generate_guest_token,
    generate_superset_context,
    get_ccx_courses,
    get_competency_api,
    get_model,
    get_or_create_xapi_actor_id,
    get_tags_for_block,
    get_user_dashboard_locale,
    get_xapi_actor_ids,
    get_xapi_external_id_type_id,
)
from test_utils.helpers import course_factory

COURSE_ID = "course-v1:org+course+run"


class TestUtils(TestCase):
    """
    Test utils module
    """

    @patch("platform_plugin_aspects.utils.import_module")
    @patch.object(
        settings,
        "EVENT_SINK_CLICKHOUSE_MODEL_CONFIG",
        {"my_model": {"module": "myapp.models", "model": "MyModel"}},
    )
    @patch("platform_plugin_aspects.utils.logger")
    def test_get_model_success(self, mock_log, mock_import_module):
        mock_model = Mock(__name__="MyModel")
        mock_import_module.return_value = Mock(MyModel=mock_model)

        model = get_model("my_model")

        mock_import_module.assert_called_once_with("myapp.models")
        self.assertIsNotNone(model)
        self.assertEqual(model.__name__, "MyModel")
        mock_log.assert_not_called()

    @patch.object(
        settings,
        "EVENT_SINK_CLICKHOUSE_MODEL_CONFIG",
        {"my_model": {"module": "myapp.models", "model": "NonExistentModel"}},
    )
    def test_get_model_non_existent_model(self):
        model = get_model("my_model")
        self.assertIsNone(model)

    @patch.object(
        settings,
        "EVENT_SINK_CLICKHOUSE_MODEL_CONFIG",
        {"my_model": {"module": "non_existent_module", "model": "MyModel"}},
    )
    def test_get_model_non_existent_module(self):
        model = get_model("my_model")

        self.assertIsNone(model)

    @patch.object(
        settings, "EVENT_SINK_CLICKHOUSE_MODEL_CONFIG", {"my_model": {"module": ""}}
    )
    def test_get_model_missing_module_and_model(self):
        model = get_model("my_model")
        self.assertIsNone(model)

    @patch.object(settings, "EVENT_SINK_CLICKHOUSE_MODEL_CONFIG", {})
    def test_get_model_missing_module_and_model_2(self):
        model = get_model("my_model")
        self.assertIsNone(model)

    @patch.object(
        settings,
        "EVENT_SINK_CLICKHOUSE_MODEL_CONFIG",
        {"my_model": {"module": "myapp.models"}},
    )
    def test_get_model_missing_model_config(self):
        model = get_model("my_model")
        self.assertIsNone(model)

    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_ccx_courses(self, mock_get_model):
        mock_get_model.return_value = mock_model = Mock()

        get_ccx_courses("dummy_key")

        mock_model.objects.filter.assert_called_once_with(course_id="dummy_key")

    @patch.object(settings, "CUSTOM_COURSES_EDX", False)
    def test_get_ccx_courses_feature_disabled(self):
        courses = get_ccx_courses("dummy_key")

        self.assertEqual(list(courses), [])

    def test_generate_superset_context(self):
        """
        Test generate_superset_context
        """
        context = {"course_id": COURSE_ID}
        dashboards = settings.ASPECTS_INSTRUCTOR_DASHBOARDS

        dashboards.append(
            {
                "slug": "test-slug",
                "uuid": "3ea6e738-989d-4325-8f93-82bb684dab5c",
                "allow_translations": False,
            }
        )

        context = generate_superset_context(
            context,
            dashboards=dashboards,
            language="en_US",
        )

        self.assertEqual(
            context["superset_guest_token_url"],
            f"https://lms.url/superset_guest_token/{COURSE_ID}",
        )

        self.assertEqual(len(context["superset_dashboards"]), len(dashboards))
        self.assertEqual(context["superset_url"], "http://superset-dummy-url/")
        self.assertNotIn("exception", context)

    @patch("platform_plugin_aspects.utils.SupersetClient")
    def test_generate_guest_token_with_superset_client_http_error(
        self, mock_superset_client
    ):
        """
        Test generate_guest_token when Superset throws an HTTP error.
        """
        filter_mock = Mock()
        user_mock = Mock()
        response_mock = Mock()
        mock_superset_client.side_effect = HTTPError(
            "server error", response=response_mock
        )

        with self.assertRaises(ImproperlyConfigured):
            generate_guest_token(
                user=user_mock,
                course=COURSE_ID,
                dashboards=[{"name": "test", "uuid": "test-dashboard-uuid"}],
                filters=[filter_mock],
            )

        mock_superset_client.assert_called_once()

    @patch("platform_plugin_aspects.utils.SupersetClient")
    def test_generate_guest_token_with_superset_client_exception(
        self, mock_superset_client
    ):
        """
        Test generate_guest_token when there's a general Exception.
        """
        filter_mock = Mock()
        user_mock = Mock()
        mock_superset_client.side_effect = Exception("test-exception")

        with self.assertRaises(ImproperlyConfigured):
            generate_guest_token(
                user=user_mock,
                course=COURSE_ID,
                dashboards=[{"name": "test", "uuid": "test-dashboard-uuid"}],
                filters=[filter_mock],
            )

        mock_superset_client.assert_called_once()

    @patch("platform_plugin_aspects.utils.SupersetClient")
    def test_generate_guest_token_succesful(self, mock_superset_client):
        """
        Test generate_guest_token works.
        """
        response_mock = Mock(status_code=200)
        mock_superset_client.return_value.session.post.return_value = response_mock
        response_mock.json.return_value = {
            "token": "test-token",
        }

        filter_mock = Mock()
        user_mock = Mock()
        dashboards = [{"name": "test", "uuid": "test-dashboard-uuid"}]

        token = generate_guest_token(
            user=user_mock,
            course=COURSE_ID,
            dashboards=dashboards,
            filters=[filter_mock],
        )

        mock_superset_client.assert_called_once()
        self.assertEqual(token, "test-token")

    @patch("platform_plugin_aspects.utils.SupersetClient")
    def test_generate_guest_token_loc(self, mock_superset_client):
        """
        Test generate_guest_token works.
        """
        response_mock = Mock(status_code=200)
        mock_superset_client.return_value.session.post.return_value = response_mock
        response_mock.json.return_value = {
            "token": "test-token",
        }

        filter_mock = Mock()
        user_mock = Mock()
        dashboards = [
            {
                "name": "test",
                "uuid": "1d6bf904-f53f-47fd-b1c9-6cd7e284d286",
                "allow_translations": True,
            }
        ]

        token = generate_guest_token(
            user=user_mock,
            course=COURSE_ID,
            dashboards=dashboards,
            filters=[filter_mock],
        )

        mock_superset_client.assert_called_once()
        self.assertEqual(token, "test-token")

        # We should have one resource for en_US, one for es_419, and one untranslated
        calls = mock_superset_client.return_value.session.post.call_args
        self.assertEqual(len(calls[1]["json"]["resources"]), 3)

    @patch("platform_plugin_aspects.utils._get_object_tags")
    def test_get_tags_for_block(self, mock_get_object_tags):
        """
        Tests that get_tags_for_block works when mocking the openedx dependency.
        """
        course = course_factory()
        mock_taxonomy1 = Mock()
        mock_taxonomy1.name = "Taxonomy One"
        mock_taxonomy2 = Mock()
        mock_taxonomy2.name = "Taxonomy Two"

        def mock_tag(taxonomy, value, i, parent=None):
            """
            Returns a mock ObjectTag.
            """
            mock_tag = Mock()
            mock_tag.id = i
            mock_tag.taxonomy = taxonomy
            mock_tag.value = value
            mock_tag.tag = mock_tag
            mock_tag.tag.parent = parent
            return mock_tag

        i = 1
        mock_tag11 = mock_tag(mock_taxonomy1, "tag1.1", i)
        i += 1
        mock_tag12 = mock_tag(mock_taxonomy1, "tag1.2", i, mock_tag11.tag)
        i += 1
        mock_tag13 = mock_tag(mock_taxonomy1, "tag1.3", i, mock_tag12.tag)
        i += 1
        mock_tag21 = mock_tag(mock_taxonomy2, "tag2.1", i)
        i += 1
        mock_tag22 = mock_tag(mock_taxonomy2, "tag2.2", i)
        mock_get_object_tags.return_value = [mock_tag13, mock_tag21, mock_tag22]

        course_tags = get_tags_for_block(course.location)
        assert course_tags == [1, 2, 3, 4, 5]
        mock_get_object_tags.assert_called_once_with(course.location)

    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_user_dashboard_locale(self, mock_get_model):
        """Test that get_user_dashboard_locale gets user language with fallback to 'en'."""
        mock_get_model.return_value.get_value.return_value = "es-419"
        user = Mock()
        assert get_user_dashboard_locale(user) == "es_419"
        mock_get_model.assert_called_once()
        mock_get_model.reset_mock()

        mock_get_model.return_value.get_value.return_value = None
        user = Mock()
        assert get_user_dashboard_locale(user) == "en"
        mock_get_model.assert_called_once()
        mock_get_model.reset_mock()

        mock_get_model.return_value.get_value.return_value = "not-a-language"
        user = Mock()
        assert get_user_dashboard_locale(user) == "en"
        mock_get_model.assert_called_once()

    @staticmethod
    def _mock_external_id_model(mock_get_model, type_id=3):
        """Make get_model("external_id") return an ExternalId whose "xapi" type has type_id."""
        ExternalId = mock_get_model.return_value
        ExternalIdType = ExternalId._meta.get_field.return_value.related_model
        ExternalIdType.objects.filter.return_value.values_list.return_value.first.return_value = (
            type_id
        )
        return ExternalId, ExternalIdType

    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_xapi_external_id_type_id(self, mock_get_model):
        """Test that the "xapi" type id is looked up once and then cached."""
        get_xapi_external_id_type_id.cache_clear()
        self.addCleanup(get_xapi_external_id_type_id.cache_clear)
        ExternalId, ExternalIdType = self._mock_external_id_model(mock_get_model)

        assert get_xapi_external_id_type_id() == 3
        assert get_xapi_external_id_type_id() == 3

        ExternalId._meta.get_field.assert_called_once_with("external_id_type")
        ExternalIdType.objects.filter.assert_called_once_with(name="xapi")

    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_xapi_external_id_type_id_missing_type(self, mock_get_model):
        """Test that a missing "xapi" type fails loudly and is not cached."""
        get_xapi_external_id_type_id.cache_clear()
        self.addCleanup(get_xapi_external_id_type_id.cache_clear)
        _, ExternalIdType = self._mock_external_id_model(mock_get_model, type_id=None)

        with self.assertRaises(ValueError):
            get_xapi_external_id_type_id()
        with self.assertRaises(ValueError):
            get_xapi_external_id_type_id()

        assert ExternalIdType.objects.filter.call_count == 2

    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_xapi_external_id_type_id_missing_model(self, mock_get_model):
        """Test that get_xapi_external_id_type_id fails loudly without the ExternalId model."""
        get_xapi_external_id_type_id.cache_clear()
        self.addCleanup(get_xapi_external_id_type_id.cache_clear)
        mock_get_model.return_value = None

        with self.assertRaises(ValueError):
            get_xapi_external_id_type_id()

    @patch("platform_plugin_aspects.utils.get_xapi_external_id_type_id", return_value=3)
    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_or_create_xapi_actor_id(self, mock_get_model, _mock_type_id):
        """Test that get_or_create_xapi_actor_id returns the user's xapi ExternalId."""
        external_id = Mock(
            external_user_id=UUID("29e5b22b-b457-49fa-9633-6c0123305d18")
        )
        ExternalId = mock_get_model.return_value
        ExternalId.objects.get_or_create.return_value = (external_id, False)
        user = Mock()

        assert (
            get_or_create_xapi_actor_id(user) == "29e5b22b-b457-49fa-9633-6c0123305d18"
        )
        mock_get_model.assert_called_once_with("external_id")
        ExternalId.objects.get_or_create.assert_called_once_with(
            user=user, external_id_type_id=3
        )

    @patch(
        "platform_plugin_aspects.utils.get_xapi_external_id_type_id",
        side_effect=ValueError,
    )
    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_or_create_xapi_actor_id_missing_type(
        self, mock_get_model, _mock_type_id
    ):
        """Test that get_or_create_xapi_actor_id fails loudly without the xapi ExternalIdType."""
        with self.assertRaises(ValueError):
            get_or_create_xapi_actor_id(Mock())

        mock_get_model.return_value.objects.get_or_create.assert_not_called()

    @patch("platform_plugin_aspects.utils.get_xapi_external_id_type_id", return_value=3)
    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_xapi_actor_ids(self, mock_get_model, _mock_type_id):
        """Test that get_xapi_actor_ids maps user ids to xapi actor ids in one query."""
        external_ids = mock_get_model.return_value.objects.filter.return_value
        external_ids.values_list.return_value = [
            (7, UUID("29e5b22b-b457-49fa-9633-6c0123305d18")),
        ]

        actor_ids = get_xapi_actor_ids([7, 8, 7])

        assert actor_ids == {7: "29e5b22b-b457-49fa-9633-6c0123305d18"}
        mock_get_model.assert_called_once_with("external_id")
        mock_get_model.return_value.objects.filter.assert_called_once_with(
            user_id__in={7, 8}, external_id_type_id=3
        )
        external_ids.values_list.assert_called_once_with("user_id", "external_user_id")

    @patch("platform_plugin_aspects.utils.get_xapi_external_id_type_id", return_value=3)
    @patch("platform_plugin_aspects.utils.get_model")
    def test_create_xapi_actor_ids(self, mock_get_model, _mock_type_id):
        """Test that create_xapi_actor_ids inserts all missing ids at once and reads them back."""
        ExternalId = mock_get_model.return_value
        created = [Mock(), Mock()]
        ExternalId.objects.filter.return_value.select_related.return_value = created

        result = create_xapi_actor_ids([7, 8, 7])

        assert result == created
        ExternalId.objects.bulk_create.assert_called_once()
        rows = ExternalId.objects.bulk_create.call_args.args[0]
        assert ExternalId.objects.bulk_create.call_args.kwargs == {
            "ignore_conflicts": True
        }
        assert len(rows) == 2
        new_ids = [call.kwargs for call in ExternalId.call_args_list]
        assert {row["user_id"] for row in new_ids} == {7, 8}
        assert {row["external_id_type_id"] for row in new_ids} == {3}
        actor_ids = {row["external_user_id"] for row in new_ids}
        assert len(actor_ids) == 2
        assert (
            set(ExternalId.objects.filter.call_args.kwargs["external_user_id__in"])
            == actor_ids
        )
        ExternalId.objects.filter.return_value.select_related.assert_called_once_with(
            "user", "external_id_type"
        )

    @patch("platform_plugin_aspects.utils.get_xapi_external_id_type_id", return_value=3)
    @patch("platform_plugin_aspects.utils.get_model")
    def test_create_xapi_actor_ids_empty(self, mock_get_model, mock_type_id):
        """Test that create_xapi_actor_ids makes no query for an empty batch."""
        assert not create_xapi_actor_ids([])
        mock_get_model.assert_not_called()
        mock_type_id.assert_not_called()

    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_xapi_actor_ids_missing_model(self, mock_get_model):
        """Test that get_xapi_actor_ids fails loudly without the ExternalId model."""
        mock_get_model.return_value = None

        with self.assertRaises(ValueError):
            get_xapi_actor_ids([7])

    @patch("platform_plugin_aspects.utils.get_model")
    def test_get_or_create_xapi_actor_id_missing_model(self, mock_get_model):
        """Test that get_or_create_xapi_actor_id fails loudly without the ExternalId model."""
        mock_get_model.return_value = None

        with self.assertRaises(ValueError):
            get_or_create_xapi_actor_id(Mock())


@patch("platform_plugin_aspects.utils.import_module")
@patch("platform_plugin_aspects.utils.apps.get_model")
def test_get_competency_api(mock_get_model, mock_import_module):
    """
    Test the CBE API is imported once openedx-core has the CompetencyTaxonomy model.
    """
    assert get_competency_api() == mock_import_module.return_value

    mock_get_model.assert_called_once_with("openedx_learning", "CompetencyTaxonomy")
    mock_import_module.assert_called_once_with("openedx_learning.api")


@patch("platform_plugin_aspects.utils.import_module")
@patch("platform_plugin_aspects.utils.apps.get_model", side_effect=LookupError)
def test_get_competency_api_without_cbe(_, mock_import_module):
    """
    Test there is no CBE API when openedx-core has no CompetencyTaxonomy model.
    """
    assert get_competency_api() is None
    mock_import_module.assert_not_called()


@patch(
    "platform_plugin_aspects.utils.import_module",
    side_effect=ImportError("broken"),
)
@patch("platform_plugin_aspects.utils.apps.get_model")
def test_get_competency_api_raises_a_broken_import(_, __):
    """
    Test an import error with the model present is raised, not reported as "no CBE".
    """
    with pytest.raises(ImportError):
        get_competency_api()

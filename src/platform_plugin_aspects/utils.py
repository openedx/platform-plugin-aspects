"""
Utilities for the Aspects app.
"""

from __future__ import annotations

import copy
import logging
import os
import uuid
from functools import lru_cache
from importlib import import_module
from urllib.parse import urljoin

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse
from requests.exceptions import HTTPError
from supersetapiclient.client import SupersetClient
from xblock.reference.user_service import XBlockUser

logger = logging.getLogger(__name__)

if settings.DEBUG:  # pragma: no cover
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"


def _(text):
    """
    Define a dummy `gettext` replacement to make string extraction tools scrape strings marked for translation.
    """
    return text


DEFAULT_FILTERS_FORMAT = [
    "org = '{course_id.org}'",
    "course_key = '{course_id}'",
]


DEFAULT_USER_LANGUAGE = "en"

# ExternalIdType name event-routing-backends uses for the xAPI actor id.
XAPI_EXTERNAL_ID_TYPE = "xapi"


def generate_superset_context(
    context,
    dashboards,
    language=None,
) -> dict:
    """
    Update context with superset token and dashboard id.

    Args:
        context (dict): the context for the instructor dashboard. It must include a course_id.
        user (XBlockUser or User): the current user.
        superset_config (dict): superset config.
        dashboards (list): list of superset dashboard uuid.
        filters (list): list of filters to apply to the dashboard.
        language (str): the language code of the end user.
    """
    course_id = context["course_id"]
    superset_config = settings.SUPERSET_CONFIG

    # We're modifying this, keep a local copy
    rtn_dashboards = copy.deepcopy(dashboards)

    if language:
        for dashboard in rtn_dashboards:
            if not dashboard.get("allow_translations"):
                continue
            dashboard["slug"] = f"{dashboard['slug']}-{language}"
            dashboard["uuid"] = get_localized_uuid(dashboard["uuid"], language)

    superset_url = _fix_service_url(superset_config.get("service_url"))

    # Use an absolute LMS URL here, just in case we're being rendered in an MFE.
    guest_token_url = urljoin(
        settings.LMS_ROOT_URL,
        reverse(
            "platform_plugin_aspects:superset_guest_token",
            kwargs={"course_id": course_id},
        ),
    )

    context.update(
        {
            "superset_dashboards": rtn_dashboards,
            "superset_url": superset_url,
            "superset_guest_token_url": guest_token_url,
        }
    )

    return context


def generate_guest_token(user, course, dashboards, filters) -> str:
    """
    Generate and return a Superset guest token for the user.

    Raise ImproperlyConfigured if the Superset API client request fails for any reason.

    Args:
        user: User object.
        course: Course object, used to populate `filters` template strings.
        dashboards: list of dashboard UUIDs to grant access to.
        filters: list of string filters to apply.

    Returns:
        tuple: Superset guest token and dashboard id.
        or None, exception if Superset is missconfigured or cannot generate guest token.
    """
    superset_config = settings.SUPERSET_CONFIG
    superset_internal_host = _fix_service_url(
        superset_config.get("internal_service_url")
        or superset_config.get("service_url")
    )
    superset_username = superset_config.get("username")
    superset_password = superset_config.get("password")

    formatted_filters = [
        filter.format(course_id=course, user=user) for filter in filters
    ]

    resources = []

    # Get permissions for all localized versions of the dashboards
    for dashboard in dashboards:
        resources.append({"type": "dashboard", "id": dashboard["uuid"]})

        if dashboard.get("allow_translations"):
            for locale in settings.SUPERSET_DASHBOARD_LOCALES:
                resources.append(
                    {
                        "type": "dashboard",
                        "id": get_localized_uuid(dashboard["uuid"], locale),
                    }
                )

    data = {
        "user": _superset_user_data(user),
        "resources": resources,
        "rls": [{"clause": filter} for filter in formatted_filters],
    }

    try:
        client = SupersetClient(
            host=superset_internal_host,
            username=superset_username,
            password=superset_password,
        )
        response = client.session.post(
            url=f"{superset_internal_host}api/v1/security/guest_token/",
            json=data,
            headers={"Content-Type": "application/json"},
        )
        response.raise_for_status()
        token = response.json().get("token")
        return token

    # We manually log the error message here because ImproperlyConfigured is eaten up the stack
    except HTTPError as exc:
        err = f"""Unable to fetch Superset guest token, mostly likely due to invalid
        settings.SUPERSET_CONFIG or because one of the dashboard UUIDs requested does not
        exist in Superset.\n
        {exc.response.status_code} {exc.response.json()} for url:
        {exc.response.url}, data: {data}\n\n dashboards: {dashboards}"""

        logger.error(err)
        raise ImproperlyConfigured(err) from exc

    except Exception as exc:
        err = f"""Error trying to fetch Superset guest token, mostly likely due to invalid
        settings.SUPERSET_CONFIG or because one of the dashboard UUIDs requested does not
        exist in Superset. data: {data} \n\n exception: {exc}"""
        logger.error(err)
        raise ImproperlyConfigured(err) from exc


def _fix_service_url(url: str) -> str:
    """
    Append a trailing slash to the given url, if missing.

    SupersetClient requires a trailing slash for service URLs.
    """
    if url and url[-1] != "/":
        url += "/"
    return url


def _superset_user_data(user: XBlockUser) -> dict:
    """
    Return the user properties sent to the Superset API.
    """
    # We can send more info about the user to superset
    # but Open edX only provides the full name. For now is not needed
    # and doesn't add any value so we don't send it.
    # {
    #    "first_name": "John",
    #    "last_name": "Doe",
    # }
    username = None
    # Django User
    if hasattr(user, "username"):
        username = user.username
    else:
        assert isinstance(user, XBlockUser)
        username = user.opt_attrs.get("edx-platform.username")

    return {
        "username": username,
    }


def get_competency_api():
    """
    Return ``openedx_learning.api`` if this openedx-core has competency taxonomies, else None.

    Only a missing CompetencyTaxonomy model means "no CBE". Once the model exists, an
    import error is a real breakage and is raised, not reported as "no competencies".
    """
    try:
        apps.get_model("openedx_learning", "CompetencyTaxonomy")
    except LookupError:
        return None
    return import_module("openedx_learning.api")


def get_model(model_setting):
    """Load a model from a setting."""
    MODEL_CONFIG = getattr(settings, "EVENT_SINK_CLICKHOUSE_MODEL_CONFIG", {})

    model_config = MODEL_CONFIG.get(model_setting)
    if not model_config:
        logger.error("Unable to find model config for %s", model_setting)
        return None

    module = model_config.get("module")
    if not module:
        logger.error("Module was not specified in %s", model_setting)
        return None

    model_name = model_config.get("model")
    if not model_name:
        logger.error("Model was not specified in %s", model_setting)
        return None

    try:
        model = getattr(import_module(module), model_name)
        return model
    except (ImportError, AttributeError, ModuleNotFoundError):
        logger.error("Unable to load model %s.%s", module, model_name)

    return None


def get_modulestore():  # pragma: no cover
    """
    Import and return modulestore.

    Placed here to avoid model import at startup and to facilitate mocking them in testing.
    """
    # pylint: disable=import-outside-toplevel,import-error
    from xmodule.modulestore.django import modulestore

    return modulestore()


def get_detached_xblock_types():  # pragma: no cover
    """
    Import and return DETACHED_XBLOCK_TYPES.

    Placed here to avoid model import at startup and to facilitate mocking them in testing.
    """
    # pylint: disable=import-outside-toplevel,import-error
    from xmodule.modulestore.store_utilities import DETACHED_XBLOCK_TYPES

    return DETACHED_XBLOCK_TYPES


def get_ccx_courses(course_id):
    """
    Get the CCX courses for a given course.
    """
    if getattr(settings, "CUSTOM_COURSES_EDX", False):
        return get_model("custom_course_edx").objects.filter(course_id=course_id)
    return []


def get_localized_uuid(base_uuid, language):
    """
    Generate an idempotent uuid.
    """
    base_uuid = uuid.UUID(base_uuid)
    base_namespace = uuid.uuid5(base_uuid, "superset")
    normalized_language = language.lower().replace("-", "_")
    return str(uuid.uuid5(base_namespace, normalized_language))


def _get_object_tags(usage_key):  # pragma: no cover
    """
    Wrap the Open edX tagging API method get_object_tags.
    """
    try:
        # pylint: disable=import-outside-toplevel
        from openedx.core.djangoapps.content_tagging.api import get_object_tags

        return get_object_tags(object_id=str(usage_key))
    # Pre-Redwood versions of Open edX don't have this API
    except ImportError:
        return {}


def get_tags_for_block(usage_key) -> set:
    """
    Return all the tags (and their parent tags) applied to the given block.

    Returns a set of tag id: [1, 2, 3]
    """
    object_tags = _get_object_tags(usage_key)
    serialized_tags = set()
    for object_tag in object_tags:
        tag = object_tag.tag
        while tag:
            serialized_tags.add(tag.id)
            tag = tag.parent

    return list(serialized_tags)


def _get_external_id_model():
    """
    Return the ExternalId model.

    Raises ValueError if it is missing.
    """
    ExternalId = get_model("external_id")
    if not ExternalId:
        raise ValueError("The ExternalId model could not be loaded.")
    return ExternalId


@lru_cache(maxsize=1)
def get_xapi_external_id_type_id():
    """
    Return the primary key of the "xapi" ExternalIdType.

    Cached for the life of the process: the type is created once by an
    edx-platform migration and never changes, so this saves a query on every
    actor id lookup. A missing type raises instead of being cached, so it is
    looked up again once it exists.

    Raises ValueError if the ExternalId model or the "xapi" ExternalIdType is missing.
    """
    # ExternalIdType has no get_model setting, so reach it through the foreign key.
    ExternalIdType = (
        _get_external_id_model()._meta.get_field("external_id_type").related_model
    )
    type_id = (
        ExternalIdType.objects.filter(name=XAPI_EXTERNAL_ID_TYPE)
        .values_list("id", flat=True)
        .first()
    )
    if type_id is None:
        raise ValueError(
            f"The '{XAPI_EXTERNAL_ID_TYPE}' ExternalIdType does not exist."
        )
    return type_id


def get_or_create_xapi_actor_id(user):
    """
    Return the learner's xAPI actor id, creating it if the learner has none yet.

    This is the id event-routing-backends sends as the xAPI actor (the
    learner's ExternalId of type "xapi"), so sink rows keyed by it join the
    xAPI tables and hold no PII. Creating the ExternalId fires its post_save,
    which queues an ExternalIdSink dump.

    Same result as ExternalId.add_new_user_id, but with the type id cached, so
    an existing actor id costs one query instead of two.

    Raises ValueError if the ExternalId model or the "xapi" ExternalIdType is missing.
    """
    ExternalId = _get_external_id_model()
    external_id, _ = ExternalId.objects.get_or_create(
        user=user,
        external_id_type_id=get_xapi_external_id_type_id(),
    )
    return str(external_id.external_user_id)


def get_xapi_actor_ids(user_ids):
    """
    Return ``{user_id: actor_id}`` for the learners that already have an xAPI actor id.

    One query for a whole batch, for bulk dumps. Learners without an actor id yet are
    left out: create_xapi_actor_ids creates theirs.

    Raises ValueError if the ExternalId model or the "xapi" ExternalIdType is missing.
    """
    rows = (
        _get_external_id_model()
        .objects.filter(
            user_id__in=set(user_ids),
            external_id_type_id=get_xapi_external_id_type_id(),
        )
        .values_list("user_id", "external_user_id")
    )
    return {user_id: str(external_user_id) for user_id, external_user_id in rows}


def create_xapi_actor_ids(user_ids):
    """
    Create xAPI actor ids for learners that have none, in one insert, and return them.

    For bulk dumps, where creating them one by one with get_or_create_xapi_actor_id
    costs several queries and a queued ExternalIdSink dump per learner. bulk_create
    sends no post_save, so the caller must dump the returned ExternalIds itself.

    A learner who got an actor id from another process in the meantime is skipped
    (the unique user/type pair makes the insert ignore that row) and left out of the
    result. Returns ExternalIds with their user and type loaded, as ExternalIdSink
    serializes them.

    Raises ValueError if the ExternalId model or the "xapi" ExternalIdType is missing.
    """
    new_actor_ids = {user_id: uuid.uuid4() for user_id in set(user_ids)}
    if not new_actor_ids:
        return []
    ExternalId = _get_external_id_model()
    type_id = get_xapi_external_id_type_id()
    ExternalId.objects.bulk_create(
        [
            ExternalId(
                user_id=user_id,
                external_id_type_id=type_id,
                external_user_id=actor_id,
            )
            for user_id, actor_id in new_actor_ids.items()
        ],
        ignore_conflicts=True,
    )
    # On MySQL bulk_create sets no primary keys, and the ignored rows were never
    # inserted. Read back by the UUIDs generated here: that keeps only this call's
    # rows, and loads the user and type ExternalIdSink serializes.
    return list(
        ExternalId.objects.filter(
            external_user_id__in=new_actor_ids.values()
        ).select_related("user", "external_id_type")
    )


def get_user_dashboard_locale(user):
    """

    Get the Superset dashboard locale from the user preference.

    """
    try:
        user_language = (
            get_model("user_preference").get_value(user, "pref-lang")
            or DEFAULT_USER_LANGUAGE
        )
    # If there is no user_preferences model defined this will get thrown
    except AttributeError:
        user_language = DEFAULT_USER_LANGUAGE

    formatted_language = user_language.lower().replace("-", "_")
    if formatted_language not in [
        loc.lower().replace("-", "_") for loc in settings.SUPERSET_DASHBOARD_LOCALES
    ]:
        formatted_language = DEFAULT_USER_LANGUAGE

    return formatted_language


def build_filter(filter_id, column, operator, value):
    """

    Build a Superset native filter option.

    """
    return {
        "id": filter_id,
        "extraFormData": {
            "filters": [
                {
                    "col": column,
                    "op": operator,
                    "val": value,
                },
            ],
        },
        "filterState": {
            "value": value,
        },
        "ownState": {},
    }

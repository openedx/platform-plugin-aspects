"""
Test the competency criterion sinks and their serializers.
"""

from unittest.mock import Mock, patch

from openedx_learning.models import CompetencyCriterion, CompetencyRuleProfile

from platform_plugin_aspects.sinks import (
    CompetencyCriterionSink,
    StudentCompetencyCriterionStatusSink,
)
from platform_plugin_aspects.sinks.serializers import (
    CompetencyCriterionSerializer,
    StudentCompetencyCriterionStatusSerializer,
    get_criterion_course_key,
)


def _group(course_key=None, parent=None):
    """Return a mock criteria group, course-level when ``course_key`` is given."""
    group = Mock(
        course_id=1 if course_key else None, course=Mock(course_key=course_key)
    )
    # Set after construction: "parent" is a reserved Mock() keyword.
    group.parent = parent
    return group


@patch("platform_plugin_aspects.sinks.ModelBaseSink.get_queryset")
def test_criterion_get_queryset(mock_get_queryset):
    """
    Test the criterion sink loads the object tag, rule profile and two group levels with the row.
    """
    CompetencyCriterionSink(None, None).get_queryset()

    mock_get_queryset.return_value.select_related.assert_called_once_with(
        "object_tag", "rule_profile", "group__course", "group__parent__course"
    )


@patch("platform_plugin_aspects.sinks.ModelBaseSink.get_queryset")
def test_criterion_status_get_queryset(mock_get_queryset):
    """
    Test the criterion status sink loads the learner, status, criterion and two group levels.
    """
    StudentCompetencyCriterionStatusSink(None, None).get_queryset()

    mock_get_queryset.return_value.select_related.assert_called_once_with(
        "user",
        "status",
        "criterion__object_tag",
        "criterion__group__course",
        "criterion__group__parent__course",
    )


@patch.object(CompetencyCriterionSink, "dump")
@patch.object(CompetencyCriterionSink, "get_queryset")
def test_rule_profile_criteria_dumped_in_batches(mock_get_queryset, mock_dump):
    """
    Test a rule profile's criteria go out as bulk dumps of at most BULK_DUMP_BATCH_SIZE rows.
    """
    criteria = mock_get_queryset.return_value.filter.return_value
    criteria.iterator.return_value = iter([1, 2, 3, 4, 5])
    sink = CompetencyCriterionSink(None, None)
    sink.BULK_DUMP_BATCH_SIZE = 2

    sink.dump_rule_profile_criteria(9)

    mock_get_queryset.return_value.filter.assert_called_once_with(rule_profile_id=9)
    assert [c.args for c in mock_dump.call_args_list] == [([1, 2],), ([3, 4],), ([5],)]
    assert all(c.kwargs == {"many": True} for c in mock_dump.call_args_list)


@patch.object(CompetencyCriterionSink, "dump")
@patch.object(CompetencyCriterionSink, "get_queryset")
def test_rule_profile_without_criteria_sends_nothing(mock_get_queryset, mock_dump):
    """
    Test a profile no criterion uses sends no empty insert.
    """
    mock_get_queryset.return_value.filter.return_value.iterator.return_value = iter([])

    CompetencyCriterionSink(None, None).dump_rule_profile_criteria(9)

    mock_dump.assert_not_called()


@patch.object(StudentCompetencyCriterionStatusSink, "get_queryset")
def test_criterion_status_get_object(mock_get_queryset):
    """
    Test a single dump goes through get_queryset.
    """
    result = StudentCompetencyCriterionStatusSink(None, None).get_object(7)

    mock_get_queryset.return_value.get.assert_called_once_with(id=7)
    assert result == mock_get_queryset.return_value.get.return_value


def test_course_key_walks_up_to_the_course_level_group():
    """
    Test the course key comes from the nearest ancestor group with a course run, at any depth.
    """
    course_level = _group("course-v1:Org+C+R", parent=_group())
    leaf = _group(parent=_group(parent=course_level))

    assert get_criterion_course_key(Mock(group=leaf)) == "course-v1:Org+C+R"
    assert get_criterion_course_key(Mock(group=course_level)) == "course-v1:Org+C+R"


def test_course_key_is_empty_without_a_course_level_group():
    """
    Test a criterion under no course-level group gets an empty course key, not an error.
    """
    assert get_criterion_course_key(Mock(group=_group(parent=_group()))) == ""


def test_criterion_fields():
    """
    Test the exact field order: sink inserts are positional, so it is the ClickHouse column order.
    """
    assert CompetencyCriterionSerializer.Meta.fields == [
        "id",
        "uuid",
        "leaf_group_id",
        "tag_id",
        "taxonomy_id",
        "object_id",
        "course_key",
        "rule_source",
        "rule_profile_id",
        "rule_type",
        "rule_payload",
        "archived",
        "dump_id",
        "time_last_dumped",
    ]


def test_criterion_status_fields():
    """
    Test the exact field order, and that the learner row carries no rule.
    """
    assert StudentCompetencyCriterionStatusSerializer.Meta.fields == [
        "id",
        "actor_id",
        "criterion_id",
        "tag_id",
        "taxonomy_id",
        "object_id",
        "course_key",
        "status_id",
        "status_name",
        "created",
        "modified",
        "dump_id",
        "time_last_dumped",
    ]


def test_criterion_rule_from_its_profile():
    """
    Test a criterion's rule fields come from its rule profile, through openedx-core's real API.
    """
    profile = CompetencyRuleProfile(
        id=3,
        rule_type="Grade",
        rule_payload={"value": 0.8, "op": "gte", "scale": "percent"},
    )
    criterion = CompetencyCriterion(id=1, rule_profile=profile, archived=False)
    serializer = CompetencyCriterionSerializer()

    assert serializer.get_rule_source(criterion) == "profile"
    assert serializer.get_rule_profile_id(criterion) == 3
    assert serializer.get_rule_type(criterion) == "Grade"
    assert (
        serializer.get_rule_payload(criterion)
        == '{"op": "gte", "scale": "percent", "value": 0.8}'
    )
    assert serializer.get_archived(criterion) == 0


def test_criterion_rule_from_its_override():
    """
    Test an override criterion's rule, and its rule_profile_id of 0: CSV can't carry a NULL.
    """
    criterion = CompetencyCriterion(
        id=7,
        rule_type_override="Grade",
        rule_payload_override={"value": 0.7, "op": "gte", "scale": "percent"},
        archived=True,
    )
    serializer = CompetencyCriterionSerializer()

    assert serializer.get_rule_source(criterion) == "override"
    assert serializer.get_rule_profile_id(criterion) == 0
    assert (
        serializer.get_rule_payload(criterion)
        == '{"op": "gte", "scale": "percent", "value": 0.7}'
    )
    assert serializer.get_archived(criterion) == 1


@patch("platform_plugin_aspects.sinks.serializers.get_competency_api")
def test_criterion_rule_resolved_once_per_criterion(mock_get_competency_api):
    """
    Test the serializer asks openedx-core for a criterion's rule once, for all four rule fields.
    """
    api = mock_get_competency_api.return_value
    api.get_effective_competency_rule.return_value = Mock(
        source="profile", rule_profile_id=1, rule_type="Grade", rule_payload={}
    )
    serializer = CompetencyCriterionSerializer()
    criterion = Mock(pk=4)

    for get_field in (
        serializer.get_rule_source,
        serializer.get_rule_profile_id,
        serializer.get_rule_type,
        serializer.get_rule_payload,
    ):
        get_field(criterion)

    api.get_effective_competency_rule.assert_called_once_with(criterion)


@patch("platform_plugin_aspects.sinks.ModelBaseSink.is_enabled", return_value=True)
def test_criterion_sink_on_with_this_openedx_core(_mock_is_enabled):
    """
    Test the criterion sink finds get_effective_competency_rule in the installed openedx-core.
    """
    assert CompetencyCriterionSink.is_enabled()


@patch("platform_plugin_aspects.sinks.competency_criterion_sink.get_competency_api")
@patch("platform_plugin_aspects.sinks.ModelBaseSink.is_enabled", return_value=True)
def test_criterion_sink_needs_get_effective_competency_rule(
    _mock_is_enabled, mock_get_competency_api
):
    """
    Test the criterion sink is off when openedx-core has no get_effective_competency_rule (< 1.33.0).
    """
    mock_get_competency_api.return_value = Mock(spec=[])  # openedx-core < 1.33.0
    assert not CompetencyCriterionSink.is_enabled()


@patch("platform_plugin_aspects.sinks.competency_criterion_sink.get_competency_api")
@patch("platform_plugin_aspects.sinks.ModelBaseSink.is_enabled", return_value=False)
def test_criterion_sink_off_skips_the_core_check(
    _mock_is_enabled, mock_get_competency_api
):
    """
    Test a disabled criterion sink doesn't look at openedx-core at all.
    """
    assert not CompetencyCriterionSink.is_enabled()
    mock_get_competency_api.assert_not_called()


@patch("platform_plugin_aspects.sinks.serializers.get_or_create_xapi_actor_id")
def test_criterion_status_actor_id(mock_get_or_create_xapi_actor_id):
    """
    Test the learner is serialized as their xAPI actor id.
    """
    status = Mock()

    actor_id = StudentCompetencyCriterionStatusSerializer().get_actor_id(status)

    assert actor_id == mock_get_or_create_xapi_actor_id.return_value
    mock_get_or_create_xapi_actor_id.assert_called_once_with(status.user)

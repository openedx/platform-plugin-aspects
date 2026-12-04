"""
Test the course enrollment sink module.
"""

from unittest.mock import Mock, patch
from uuid import UUID

import pytest

from platform_plugin_aspects.sinks import CourseEnrollmentSink


@patch("platform_plugin_aspects.sinks.ModelBaseSink.get_queryset")
def test_get_queryset(mock_get_queryset):
    """
    Test the get_queryset method.
    """
    sink = CourseEnrollmentSink(None, None)

    sink.get_queryset()

    mock_get_queryset.assert_called_once_with(None)
    mock_get_queryset.return_value.select_related.assert_called_once_with("user")


@patch("platform_plugin_aspects.sinks.course_enrollment_sink.ExternalIdSink")
@patch("platform_plugin_aspects.sinks.course_enrollment_sink.create_xapi_actor_ids")
@patch("platform_plugin_aspects.sinks.course_enrollment_sink.get_xapi_actor_ids")
def test_get_serializer_context_many(
    mock_get_xapi_actor_ids, mock_create_xapi_actor_ids, mock_external_id_sink
):
    """
    Test that a bulk dump loads the batch's actor ids in one call and creates none
    when every learner has one.
    """
    mock_get_xapi_actor_ids.return_value = {7: "actor-7", 8: "actor-8"}
    sink = CourseEnrollmentSink(None, None)
    enrollments = [Mock(user_id=7), Mock(user_id=8), Mock(user_id=7)]

    context = sink.get_serializer_context(enrollments, many=True)

    assert context == {"xapi_actor_ids": {7: "actor-7", 8: "actor-8"}}
    mock_get_xapi_actor_ids.assert_called_once_with({7, 8})
    mock_create_xapi_actor_ids.assert_not_called()
    mock_external_id_sink.assert_not_called()


@patch("platform_plugin_aspects.sinks.course_enrollment_sink.ExternalIdSink")
@patch("platform_plugin_aspects.sinks.course_enrollment_sink.create_xapi_actor_ids")
@patch("platform_plugin_aspects.sinks.course_enrollment_sink.get_xapi_actor_ids")
def test_get_serializer_context_creates_missing(
    mock_get_xapi_actor_ids, mock_create_xapi_actor_ids, mock_external_id_sink
):
    """
    Test that learners without an actor id get one in a single bulk create, and that
    the new ExternalIds are dumped together.
    """
    mock_get_xapi_actor_ids.return_value = {7: "actor-7"}
    created = [
        Mock(user_id=8, external_user_id=UUID("29e5b22b-b457-49fa-9633-6c0123305d18"))
    ]
    mock_create_xapi_actor_ids.return_value = created
    mock_external_id_sink.is_enabled.return_value = True
    sink = CourseEnrollmentSink({"url": "x"}, Mock())

    context = sink.get_serializer_context([Mock(user_id=7), Mock(user_id=8)], many=True)

    assert context == {
        "xapi_actor_ids": {7: "actor-7", 8: "29e5b22b-b457-49fa-9633-6c0123305d18"}
    }
    mock_create_xapi_actor_ids.assert_called_once_with({8})
    mock_external_id_sink.assert_called_once_with({"url": "x"}, sink.log)
    mock_external_id_sink.return_value.dump.assert_called_once_with(created, many=True)


@patch("platform_plugin_aspects.sinks.course_enrollment_sink.ExternalIdSink")
def test_dump_created_external_ids_sink_disabled(mock_external_id_sink):
    """
    Test that new ExternalIds aren't dumped when the external_id sink is off.
    """
    mock_external_id_sink.is_enabled.return_value = False
    sink = CourseEnrollmentSink(None, Mock())

    sink.dump_created_external_ids([Mock()])

    mock_external_id_sink.assert_not_called()


@patch("platform_plugin_aspects.sinks.course_enrollment_sink.ExternalIdSink")
def test_dump_created_external_ids_none_created(mock_external_id_sink):
    """
    Test that nothing is dumped when no ExternalId was created.
    """
    sink = CourseEnrollmentSink(None, Mock())

    sink.dump_created_external_ids([])

    mock_external_id_sink.assert_not_called()
    mock_external_id_sink.is_enabled.assert_not_called()


@patch("platform_plugin_aspects.sinks.course_enrollment_sink.ExternalIdSink")
def test_dump_created_external_ids_failure_is_logged(mock_external_id_sink):
    """
    Test that a failed ExternalId dump logs its repair command and stops the enrollment dump.
    """
    mock_external_id_sink.is_enabled.return_value = True
    mock_external_id_sink.return_value.dump.side_effect = Exception("down")
    log = Mock()
    sink = CourseEnrollmentSink(None, log)

    with pytest.raises(Exception, match="down"):
        sink.dump_created_external_ids([Mock(pk=11), Mock(pk=12)])

    log.exception.assert_called_once()
    assert "--object external_id --force --ids 11 12" in log.exception.call_args[0][0]


@patch("platform_plugin_aspects.sinks.course_enrollment_sink.get_xapi_actor_ids")
def test_get_serializer_context_single(mock_get_xapi_actor_ids):
    """
    Test that a single enrollment skips the prefetch.
    """
    sink = CourseEnrollmentSink(None, None)

    assert not sink.get_serializer_context(Mock(user_id=7), many=False)
    mock_get_xapi_actor_ids.assert_not_called()


def test_bulk_insert_params():
    """
    Test that inserts parse time_last_dumped's UTC offset into the DateTime64 column.
    """
    assert (
        CourseEnrollmentSink.CLICKHOUSE_BULK_INSERT_PARAMS["date_time_input_format"]
        == "best_effort"
    )

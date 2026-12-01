"""
Test the course enrollment sink module.
"""

from unittest.mock import patch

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

def test_bulk_insert_params():
    """
    Test that inserts parse time_last_dumped's UTC offset into the DateTime64 column.
    """
    assert (
        CourseEnrollmentSink.CLICKHOUSE_BULK_INSERT_PARAMS["date_time_input_format"]
        == "best_effort"
    )

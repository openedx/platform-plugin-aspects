"""Course enrollment sink"""

from platform_plugin_aspects.sinks.base_sink import ModelBaseSink
from platform_plugin_aspects.sinks.serializers import CourseEnrollmentSerializer


class CourseEnrollmentSink(ModelBaseSink):  # pylint: disable=abstract-method
    """
    Sink for user CourseEnrollment model
    """

    model = "course_enrollment"
    unique_key = "id"
    clickhouse_table_name = "course_enrollment"
    timestamp_field = "time_last_dumped"
    name = "Course Enrollment"
    serializer_class = CourseEnrollmentSerializer

    # time_last_dumped has a UTC offset, which DateTime64 only parses with "best_effort"
    CLICKHOUSE_BULK_INSERT_PARAMS = {
        **ModelBaseSink.CLICKHOUSE_BULK_INSERT_PARAMS,
        "date_time_input_format": "best_effort",
    }

    def get_queryset(self, start_pk=None):
        return super().get_queryset(start_pk).select_related("user")

"""Course enrollment sink"""

from platform_plugin_aspects.sinks.base_sink import ModelBaseSink
from platform_plugin_aspects.sinks.external_id_sink import ExternalIdSink
from platform_plugin_aspects.sinks.serializers import CourseEnrollmentSerializer
from platform_plugin_aspects.utils import create_xapi_actor_ids, get_xapi_actor_ids


class CourseEnrollmentSink(ModelBaseSink):  # pylint: disable=abstract-method
    """
    Sink for user CourseEnrollment model.

    A bulk dump also creates the missing xAPI ExternalIds of its learners in the LMS
    database, and dumps them through ExternalIdSink.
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

    def get_serializer_context(self, item, many=False):
        """
        Load the batch's xAPI actor ids, creating the missing ones, in a few queries.

        Without this, each enrollment would look up its learner's actor id, and each
        learner without one would get it created alone, with its own ExternalIdSink
        dump. That is the common case in a first backfill.
        """
        if not many:
            return {}
        user_ids = {enrollment.user_id for enrollment in item}
        actor_ids = get_xapi_actor_ids(user_ids)
        missing = user_ids - actor_ids.keys()
        if missing:
            created = create_xapi_actor_ids(missing)
            actor_ids.update(
                {
                    external_id.user_id: str(external_id.external_user_id)
                    for external_id in created
                }
            )
            self.dump_created_external_ids(created)
        return {"xapi_actor_ids": actor_ids}

    def dump_created_external_ids(self, external_ids):
        """
        Send newly created ExternalIds to ClickHouse in one insert, if their sink is on.

        Stands in for the per-row post_save dump that bulk_create skips. A failure is
        logged and doesn't stop the enrollment dump, as a failed post_save task
        wouldn't: dump_data_to_clickhouse --object external_id repairs it.
        """
        if not external_ids or not ExternalIdSink.is_enabled():
            return
        try:
            ExternalIdSink(self.connection_overrides, self.log).dump(
                external_ids, many=True
            )
        except Exception:  # pylint: disable=broad-exception-caught
            # Re-dumping the enrollments won't retry these: next time the ids exist.
            ids = " ".join(str(external_id.pk) for external_id in external_ids)
            self.log.exception(
                f"Error dumping {len(external_ids)} new xAPI external ids to ClickHouse."
                " Repair with: dump_data_to_clickhouse --object external_id --force"
                f" --ids {ids}"
            )

"""Competency criterion sinks: criterion definitions, and each learner's status per criterion"""

from itertools import batched

from platform_plugin_aspects.sinks.base_sink import ModelBaseSink
from platform_plugin_aspects.sinks.serializers import (
    CompetencyCriterionSerializer,
    StudentCompetencyCriterionStatusSerializer,
)
from platform_plugin_aspects.utils import get_competency_api

# Enough parent hops for a leaf group directly under the course-level group. Deeper trees
# still work: the serializer walks the rest lazily.
_COURSE_GROUP_LOOKUPS = ("group__course", "group__parent__course")


class CompetencyCriterionSink(ModelBaseSink):  # pylint: disable=abstract-method
    """
    Sink for the openedx-core CompetencyCriterion model, archived criteria included.

    One row per criterion, with its effective mastery rule. A change to a rule profile re-dumps
    every criterion that uses it (see signals.py), because the rule is resolved at dump time.

    Deletes are not sent: a criterion openedx-core deletes (only possible without learner
    progress) keeps its last row in ClickHouse.
    """

    model = "competency_criterion"
    unique_key = "id"
    clickhouse_table_name = "competency_criterion"
    timestamp_field = "time_last_dumped"
    name = "Competency Criterion"
    serializer_class = CompetencyCriterionSerializer

    @classmethod
    def is_enabled(cls):
        """
        Return True if the sink is enabled and openedx-core can resolve a criterion's rule.

        The rule comes from ``get_effective_competency_rule()``, added in openedx-core 1.33.0.
        An older openedx-core has the criterion model but not the function, so the sink stays
        off there instead of failing every dump.
        """
        return super().is_enabled() and hasattr(
            get_competency_api(), "get_effective_competency_rule"
        )

    def get_queryset(self, start_pk=None):
        return (
            super()
            .get_queryset(start_pk)
            .select_related("object_tag", "rule_profile", *_COURSE_GROUP_LOOKUPS)
        )

    def get_object(self, item_id):
        return self.get_queryset().get(id=item_id)

    def dump_rule_profile_criteria(self, rule_profile_id):
        """
        Dump every criterion that uses the rule profile, one insert per BULK_DUMP_BATCH_SIZE rows.

        A failed insert is raised; the batches already sent stay, the rest keep the old rule.
        """
        criteria = (
            self.get_queryset()
            .filter(rule_profile_id=rule_profile_id)
            .iterator(chunk_size=self.BULK_DUMP_BATCH_SIZE)
        )
        for batch in batched(criteria, self.BULK_DUMP_BATCH_SIZE):
            self.dump(list(batch), many=True)


class StudentCompetencyCriterionStatusSink(
    ModelBaseSink
):  # pylint: disable=abstract-method
    """
    Sink for the openedx-core StudentCompetencyCriterionStatus model: a learner's status on one criterion.
    """

    model = "student_competency_criterion_status"
    unique_key = "id"
    clickhouse_table_name = "student_competency_criterion_status"
    timestamp_field = "time_last_dumped"
    name = "Student Competency Criterion Status"
    serializer_class = StudentCompetencyCriterionStatusSerializer

    def get_queryset(self, start_pk=None):
        return (
            super()
            .get_queryset(start_pk)
            .select_related(
                "user",
                "status",
                "criterion__object_tag",
                *(f"criterion__{path}" for path in _COURSE_GROUP_LOOKUPS),
            )
        )

    def get_object(self, item_id):
        return self.get_queryset().get(id=item_id)

"""Django serializers for the event_sink_clickhouse app."""

import json
import uuid
from datetime import date, datetime

from django.utils import timezone
from pytz import UTC
from rest_framework import serializers

from platform_plugin_aspects.utils import (
    get_competency_api,
    get_model,
    get_or_create_xapi_actor_id,
    get_tags_for_block,
)


class DateTimeJSONEncoder(json.JSONEncoder):
    """JSON encoder aware of datetime.datetime and datetime.date objects"""

    def default(self, obj):  # pylint: disable=arguments-renamed
        """
        Serialize datetime and date objects of iso format.

        datetime objects are converted to UTC.
        """

        if isinstance(obj, datetime):
            if obj.tzinfo is None:
                # Localize to UTC naive datetime objects
                obj = UTC.localize(obj)  # pylint: disable=no-value-for-parameter
            else:
                # Convert to UTC datetime objects from other timezones
                obj = obj.astimezone(UTC)
            return obj.isoformat()
        elif isinstance(obj, date):
            return obj.isoformat()

        return super().default(obj)


class BaseSinkSerializer(serializers.Serializer):  # pylint: disable=abstract-method
    """Base sink serializer for ClickHouse."""

    dump_id = serializers.SerializerMethodField()
    time_last_dumped = serializers.SerializerMethodField()

    class Meta:
        """Meta class for base sink serializer."""

        fields = [
            "dump_id",
            "time_last_dumped",
        ]

    def get_dump_id(self, instance):  # pylint: disable=unused-argument
        """Return a unique ID for the dump."""
        return uuid.uuid4()

    def get_time_last_dumped(self, instance):  # pylint: disable=unused-argument
        """Return the timestamp for the dump."""
        return timezone.now()


class UserProfileSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """Serializer for user profile events."""

    email = serializers.CharField(source="user.email")
    username = serializers.CharField(source="user.username")

    class Meta:
        """Meta class for user profile serializer."""

        model = get_model("user_profile")

        fields = [
            "id",
            "user_id",
            "name",
            "username",
            "email",
            "meta",
            "courseware",
            "language",
            "location",
            "year_of_birth",
            "gender",
            "level_of_education",
            "mailing_address",
            "city",
            "country",
            "state",
            "goals",
            "bio",
            "profile_image_uploaded_at",
            "phone_number",
            "dump_id",
            "time_last_dumped",
        ]


class UserExternalIDSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """Serializer for user external ID events."""

    external_id_type = serializers.CharField(source="external_id_type.name")
    username = serializers.CharField(source="user.username")

    class Meta:
        """Meta class for user external ID serializer."""

        model = get_model("external_id")
        fields = [
            "external_user_id",
            "external_id_type",
            "username",
            "user_id",
            "dump_id",
            "time_last_dumped",
        ]


class UserRetirementSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """Serializer for user retirement events."""

    user_id = serializers.CharField(source="id")

    class Meta:
        """Meta class for user retirement serializer."""

        model = get_model("auth_user")
        fields = [
            "user_id",
        ]


class CourseOverviewSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """Serializer for course overview events."""

    course_data_json = serializers.SerializerMethodField()
    course_key = serializers.SerializerMethodField()
    course_start = serializers.CharField(source="start")
    course_end = serializers.CharField(source="end")

    class Meta:
        """Meta classes for course overview serializer."""

        model = get_model("course_overviews")
        fields = [
            "org",
            "course_key",
            "display_name",
            "course_start",
            "course_end",
            "enrollment_start",
            "enrollment_end",
            "self_paced",
            "course_data_json",
            "created",
            "modified",
            "dump_id",
            "time_last_dumped",
        ]

    def get_course_data_json(self, overview):
        """Return the course data as a JSON string."""
        json_fields = {
            "advertised_start": getattr(overview, "advertised_start", ""),
            "announcement": getattr(overview, "announcement", ""),
            "lowest_passing_grade": float(
                getattr(overview, "lowest_passing_grade", 0.0)
            ),
            "invitation_only": getattr(overview, "invitation_only", ""),
            "max_student_enrollments_allowed": getattr(
                overview, "max_student_enrollments_allowed", None
            ),
            "effort": getattr(overview, "effort", ""),
            "enable_proctored_exams": getattr(overview, "enable_proctored_exams", ""),
            "entrance_exam_enabled": getattr(overview, "entrance_exam_enabled", ""),
            "external_id": getattr(overview, "external_id", ""),
            "language": getattr(overview, "language", ""),
            "tags": get_tags_for_block(overview.id),
        }
        return json.dumps(json_fields, cls=DateTimeJSONEncoder)

    def get_course_key(self, overview):
        """Return the course key as a string."""
        return str(overview.id)


class CourseEnrollmentSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """
    Serializer for the Course Enrollment model.

    Learners are identified only by their xAPI ``actor_id``, so the table holds no PII,
    is written whatever ``ASPECTS_ENABLE_PII`` says, and joins the xAPI tables and the
    other learner sinks. The ``username`` and ``user_id`` columns were removed as a
    privacy fix: https://github.com/openedx/tutor-contrib-aspects/issues/1403

    Sink inserts are positional CSV, so the field order is the ClickHouse column order.
    """

    course_key = serializers.SerializerMethodField()
    actor_id = serializers.SerializerMethodField()

    class Meta:
        """Meta class for the CourseEnrollmentSerializer"""

        model = get_model("course_enrollment")
        fields = [
            "id",
            "course_key",
            "created",
            "is_active",
            "mode",
            "dump_id",
            "time_last_dumped",
            "actor_id",
        ]

    def get_course_key(self, obj):
        """Return the course key as a string."""
        return str(obj.course_id)

    def get_actor_id(self, instance):
        """
        Return the learner's xAPI actor id.

        A bulk dump passes the whole batch's actor ids, created ones included, in the
        ``xapi_actor_ids`` context. The fallback query runs for a single-row (signal)
        dump, or for a learner whose id another process created during the batch.
        """
        actor_id = self.context.get("xapi_actor_ids", {}).get(instance.user_id)
        return actor_id or get_or_create_xapi_actor_id(instance.user)


class CatalogPathwaySerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """Serializer for the CatalogPathway model."""

    org = serializers.CharField(source="org.short_name")
    category_code = serializers.CharField(source="category.category_code")
    category_title = serializers.CharField(source="category.title")
    is_deleted = serializers.SerializerMethodField()

    class Meta:
        """Meta class for the CatalogPathwaySerializer"""

        model = get_model("catalog_pathway")
        fields = [
            "id",
            "org",
            "pathway_code",
            "title",
            "category_code",
            "category_title",
            "created",
            "modified",
            "dump_id",
            "time_last_dumped",
            "is_deleted",
        ]

    def get_is_deleted(self, instance):  # pylint: disable=unused-argument
        """
        Saved pathways are never deleted; CatalogPathwayTombstoneSink writes deletions.

        0 rather than False: the column is the UInt8 is_deleted of a ReplacingMergeTree, and
        ClickHouse won't parse a CSV "False" as a UInt8.
        """
        return 0


class PathwayEnrollmentSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """
    Serializer for the PathwayEnrollment model.

    The learner is stored as their xAPI actor id instead of user_id to keep the table PII free.
    """

    actor_id = serializers.SerializerMethodField()

    class Meta:
        """Meta class for the PathwayEnrollmentSerializer"""

        model = get_model("pathway_enrollment")
        fields = [
            "id",
            "catalog_pathway_id",
            "actor_id",
            "created",
            "modified",
            "is_active",
            "dump_id",
            "time_last_dumped",
        ]

    def get_actor_id(self, instance):
        """Return the learner's xAPI actor id instead of any user identifier."""
        return get_or_create_xapi_actor_id(instance.user)


class StudentCompetencyStatusSerializer(
    BaseSinkSerializer, serializers.ModelSerializer
):
    """
    Serializer for the openedx-core StudentCompetencyStatus model.

    ``created`` is when the learner first got a status for the competency. openedx-core
    only raises statuses today, so ``modified`` on a Demonstrated row is when they
    demonstrated it. That is current behavior, not a promise: a later staff edit or
    recalculation could move it.
    """

    actor_id = serializers.SerializerMethodField()
    taxonomy_id = serializers.IntegerField(source="tag.taxonomy_id")
    status_name = serializers.CharField(source="status.status")

    class Meta:
        """Meta class for the StudentCompetencyStatusSerializer"""

        model = get_model("student_competency_status")
        fields = [
            "id",
            "actor_id",
            "tag_id",
            "taxonomy_id",
            "status_id",
            "status_name",
            "created",
            "modified",
            "dump_id",
            "time_last_dumped",
        ]

    def get_actor_id(self, instance):
        """Return the learner's xAPI actor id instead of any user identifier."""
        return get_or_create_xapi_actor_id(instance.user)


class StudentCompetencyCourseStatusSerializer(
    BaseSinkSerializer, serializers.ModelSerializer
):
    """
    Serializer for the openedx-core StudentCompetencyCriteriaGroupStatus model.

    Only course-level groups are sunk (see StudentCompetencyCourseStatusSink): a
    row is the learner's status for one competency in one course run. The group's
    competency and course key are denormalized so ClickHouse needs no criteria-group table.
    """

    actor_id = serializers.SerializerMethodField()
    tag_id = serializers.IntegerField(source="group.tag_id")
    taxonomy_id = serializers.IntegerField(source="group.tag.taxonomy_id")
    course_key = serializers.CharField(source="group.course.course_key")
    status_name = serializers.CharField(source="status.status")

    class Meta:
        """Meta class for the StudentCompetencyCourseStatusSerializer"""

        model = get_model("student_competency_course_status")
        fields = [
            "id",
            "actor_id",
            "group_id",
            "tag_id",
            "taxonomy_id",
            "course_key",
            "status_id",
            "status_name",
            "created",
            "modified",
            "dump_id",
            "time_last_dumped",
        ]

    def get_actor_id(self, instance):
        """Return the learner's xAPI actor id instead of any user identifier."""
        return get_or_create_xapi_actor_id(instance.user)


class TagSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """Serializer for the Tag model."""

    lineage = serializers.SerializerMethodField()

    class Meta:
        """Meta class for the TagSerializer."""

        model = get_model("tag")
        fields = [
            "id",
            "taxonomy",
            "parent",
            "value",
            "external_id",
            "lineage",
            "dump_id",
            "time_last_dumped",
        ]

    def get_lineage(self, instance):
        return json.dumps(instance.get_lineage())


class ObjectTagSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """Serializer for the ObjectTag model."""

    lineage = serializers.SerializerMethodField()

    class Meta:
        """Meta class for the ObjectTagSerializer"""

        model = get_model("object_tag")
        fields = [
            "id",
            "object_id",
            "taxonomy",
            "tag",
            "_value",
            "_export_id",
            "lineage",
            "dump_id",
            "time_last_dumped",
        ]

    def get_lineage(self, instance):
        return json.dumps(instance.get_lineage())


class TaxonomySerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """
    Serializer for the Taxonomy model.

    ``taxonomy_type`` is ``competency`` for a taxonomy backed by an openedx-core
    CompetencyTaxonomy row and ``tags`` otherwise, computed the way the platform's
    taxonomy REST serializer does it (openedx_tagging ADR 0013,
    competency-taxonomy-detection). It is the last field
    because sink inserts are positional CSV and the column was added last.
    """

    taxonomy_type = serializers.SerializerMethodField()

    class Meta:
        """Meta class for the TaxonomySerializer."""

        model = get_model("taxonomy")
        fields = [
            "id",
            "name",
            "dump_id",
            "time_last_dumped",
            "taxonomy_type",
        ]

    def get_taxonomy_type(self, instance):
        """Return ``competency`` or ``tags``, through openedx-core's public CBE API."""
        competency_api = get_competency_api()
        if competency_api and competency_api.is_competency_taxonomy(instance):
            return "competency"
        return "tags"


def get_criterion_course_key(criterion):
    """
    Return the course key of the course-level group above ``criterion``, or "" if it has none.

    openedx-core puts a criterion in a leaf group, at any depth below the course-level group
    (the nearest ancestor with a course run), so the walk goes up until it finds one.
    """
    group = criterion.group
    while group is not None:
        if group.course_id is not None:
            return str(group.course.course_key)
        group = group.parent
    return ""


class CompetencyCriterionSerializer(BaseSinkSerializer, serializers.ModelSerializer):
    """
    Serializer for the openedx-core CompetencyCriterion model: one subsection assessed for one competency.

    The criterion's competency, subsection and course never change after it is created, so they
    are denormalized here and on every learner criterion status row. The effective mastery rule
    can change, through the criterion or through its rule profile, so it lives on this row only
    and is resolved by openedx-core's get_effective_competency_rule(), which grading also uses.
    """

    uuid = serializers.CharField()
    leaf_group_id = serializers.IntegerField(source="group_id")
    tag_id = serializers.IntegerField(source="object_tag.tag_id")
    taxonomy_id = serializers.IntegerField(source="object_tag.taxonomy_id")
    object_id = serializers.CharField(source="object_tag.object_id")
    course_key = serializers.SerializerMethodField()
    rule_source = serializers.SerializerMethodField()
    rule_profile_id = serializers.SerializerMethodField()
    rule_type = serializers.SerializerMethodField()
    rule_payload = serializers.SerializerMethodField()
    archived = serializers.SerializerMethodField()

    class Meta:
        """Meta class for the CompetencyCriterionSerializer"""

        model = get_model("competency_criterion")
        fields = [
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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._effective_rules = {}

    def _effective_rule(self, instance):
        """Return openedx-core's EffectiveRule for ``instance``, resolved once per row."""
        if instance.pk not in self._effective_rules:
            self._effective_rules[instance.pk] = (
                get_competency_api().get_effective_competency_rule(instance)
            )
        return self._effective_rules[instance.pk]

    def get_course_key(self, instance):
        """Return the course key of the course-level group above the criterion."""
        return get_criterion_course_key(instance)

    def get_rule_source(self, instance):
        """Return "profile" or "override": where the criterion's rule comes from."""
        return self._effective_rule(instance).source

    def get_rule_profile_id(self, instance):
        """
        Return the rule profile's id, or 0 for an override.

        The column is Int64 NOT NULL: sink inserts are CSV, where None is written as "", which
        ClickHouse would silently read as 0, so 0 is written on purpose. openedx-core ids start
        at 1, and rule_source already says which kind of rule it is.
        """
        rule_profile_id = self._effective_rule(instance).rule_profile_id
        return 0 if rule_profile_id is None else rule_profile_id

    def get_rule_type(self, instance):
        """Return the effective rule type, such as "Grade"."""
        return self._effective_rule(instance).rule_type

    def get_rule_payload(self, instance):
        """Return the effective rule payload as a JSON string, keys sorted."""
        return json.dumps(self._effective_rule(instance).rule_payload, sort_keys=True)

    def get_archived(self, instance):
        """
        Return 1 if the criterion is archived, else 0.

        This is the criterion's own flag only. openedx-core can archive a criteria group without
        archiving its criteria, and a group save doesn't re-dump them, so 0 doesn't mean "live".

        An integer, not a bool: the column is a UInt8, and ClickHouse won't parse a CSV "False" as one.
        """
        return int(instance.archived)


class StudentCompetencyCriterionStatusSerializer(
    BaseSinkSerializer, serializers.ModelSerializer
):
    """
    Serializer for the openedx-core StudentCompetencyCriterionStatus model.

    A learner's status on one criterion: Demonstrated or AttemptedNotDemonstrated, only ever
    raised. The criterion's competency, subsection and course are denormalized because they never
    change; its mastery rule is not, because it can (read it from the competency_criterion sink).
    """

    actor_id = serializers.SerializerMethodField()
    tag_id = serializers.IntegerField(source="criterion.object_tag.tag_id")
    taxonomy_id = serializers.IntegerField(source="criterion.object_tag.taxonomy_id")
    object_id = serializers.CharField(source="criterion.object_tag.object_id")
    course_key = serializers.SerializerMethodField()
    status_name = serializers.CharField(source="status.status")

    class Meta:
        """Meta class for the StudentCompetencyCriterionStatusSerializer"""

        model = get_model("student_competency_criterion_status")
        fields = [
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

    def get_actor_id(self, instance):
        """Return the learner's xAPI actor id instead of any user identifier."""
        return get_or_create_xapi_actor_id(instance.user)

    def get_course_key(self, instance):
        """Return the course key of the course-level group above the criterion."""
        return get_criterion_course_key(instance.criterion)

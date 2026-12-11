"""
Signal handler functions, mapped to specific signals in apps.py.
"""

from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import Signal, receiver
from opaque_keys import InvalidKeyError

from platform_plugin_aspects.sinks import (
    CatalogPathwaySink,
    CatalogPathwayTombstoneSink,
    CompetencyCriterionSink,
    CourseEnrollmentSink,
    ExternalIdSink,
    ObjectTagSink,
    PathwayEnrollmentSink,
    StudentCompetencyCourseStatusSink,
    StudentCompetencyCriterionStatusSink,
    StudentCompetencyStatusSink,
    TagSink,
    TaxonomySink,
    UserProfileSink,
    UserRetirementSink,
)
from platform_plugin_aspects.utils import get_model

try:
    from openedx.core.djangoapps.user_api.accounts.signals import USER_RETIRE_LMS_MISC
except ImportError:
    # Tests don't have the platform installed
    USER_RETIRE_LMS_MISC = Signal()


def receive_course_publish(  # pylint: disable=unused-argument  # pragma: no cover
    sender, course_key, **kwargs
):
    """
    Receives COURSE_PUBLISHED signal and queues the dump job.
    """
    # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
    from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
        dump_course_to_clickhouse,
    )

    dump_course_to_clickhouse.delay(str(course_key))


def receive_course_enrollment_changed(  # pylint: disable=unused-argument  # pragma: no cover
    sender, **kwargs
):
    """
    Receives ENROLL_STATUS_CHANGE signal and queues the dump job.

    Handles the course enrollment dumping in the middle of a transaction.
    If this gets fired before the transaction commits, the task may try to query
    an id that doesn't exist yet and throw an error. This should postpone
    queuing the Celery task until after the transaction is committed.
    """

    def on_course_enrollment_changed(**kwargs):
        """
        Queues the CourseEnrollment dump job when the parent transaction is committed.
        """
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        user = kwargs.get("user")
        course_id = kwargs.get("course_id")
        CourseEnrollment = get_model("course_enrollment")
        instance = CourseEnrollment.objects.get(user=user, course_id=course_id)

        sink = CourseEnrollmentSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(lambda: on_course_enrollment_changed(**kwargs))


def on_user_profile_updated_txn(*args, **kwargs):
    """
    Handle user_profile saves in the middle of a transaction.

    Handle saves in the middle of a transaction.
    If this gets fired before the transaction commits, the task may try to
    query an id that doesn't exist yet and throw an error. This should postpone
    queuing the Celery task until after the transaction is committed.
    """

    def on_user_profile_updated(instance, **kwargs):
        """
        Queues the UserProfile dump job when the parent transaction is committed.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = UserProfileSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(lambda: on_user_profile_updated(*args, **kwargs))


# Connect the UserProfile.post_save signal handler only if we have a model to attach to.
# (prevents celery errors during tests)
_user_profile = get_model("user_profile")
if _user_profile:
    post_save.connect(
        on_user_profile_updated_txn, sender=_user_profile
    )  # pragma: no cover


def on_externalid_saved_txn(*args, **kwargs):
    """
    Handle external_id saves in the middle of a transaction.

    Handle saves in the middle of a transaction.
    If this gets fired before the transaction commits, the task may try to
    query an id that doesn't exist yet and throw an error. This should postpone
    queuing the Celery task until after the transaction is committed.
    """

    def on_externalid_saved(  # pylint: disable=unused-argument  # pragma: no cover
        sender, instance, **kwargs
    ):
        """
        Receives post save signal and queues the dump job.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = ExternalIdSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(lambda: on_externalid_saved(*args, **kwargs))


# Connect the ExternalId.post_save signal handler only if we have a model to attach to.
# (prevents celery errors during tests)
_external_id = get_model("external_id")
if _external_id:
    post_save.connect(on_externalid_saved_txn, sender=_external_id)  # pragma: no cover


@receiver(USER_RETIRE_LMS_MISC)
def on_user_retirement(  # pylint: disable=unused-argument  # pragma: no cover
    sender, user, **kwargs
):
    """
    Receives a user retirement signal and queues the retire_user job.
    """
    # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
    from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
        dump_data_to_clickhouse,
    )

    sink = UserRetirementSink(None, None)
    dump_data_to_clickhouse.delay(
        sink_module=sink.__module__,
        sink_name=sink.__class__.__name__,
        object_id=str(user.id),
    )


def on_tag_saved_txn(*args, **kwargs):
    """
    Handle external_id saves in the middle of a transaction.

    Handle saves in the middle of a transaction.
    If this gets fired before the transaction commits, the task may try to
    query an id that doesn't exist yet and throw an error. This should postpone
    queuing the Celery task until after the transaction is committed.
    """

    def on_tag_saved(  # pylint: disable=unused-argument  # pragma: no cover
        sender, instance, **kwargs
    ):
        """
        Receives post save signal and queues the dump job.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = TagSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(lambda: on_tag_saved(*args, **kwargs))


# Connect the ExternalId.post_save signal handler only if we have a model to attach to.
# (prevents celery errors during tests)
_tag = get_model("tag")
if _tag:
    post_save.connect(on_tag_saved_txn, sender=_tag)  # pragma: no cover


def on_taxonomy_saved_txn(*args, **kwargs):
    """
    Handle external_id saves in the middle of a transaction.

    Handle saves in the middle of a transaction.
    If this gets fired before the transaction commits, the task may try to
    query an id that doesn't exist yet and throw an error. This should postpone
    queuing the Celery task until after the transaction is committed.
    """

    def on_taxonomy_saved(  # pylint: disable=unused-argument  # pragma: no cover
        sender, instance, **kwargs
    ):
        """
        Receives post save signal and queues the dump job.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = TaxonomySink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(lambda: on_taxonomy_saved(*args, **kwargs))


# Connect the Taxonomy.post_save signal handler only if we have a model to attach to.
# (prevents celery errors during tests)
_taxonomy = get_model("taxonomy")
if _taxonomy:
    post_save.connect(on_taxonomy_saved_txn, sender=_taxonomy)  # pragma: no cover

# A competency taxonomy is saved once, as openedx-core's CompetencyTaxonomy (a
# multi-table-inheritance child of Taxonomy), and Django sends that post_save with the
# child class only. This is the only signal that dumps a competency taxonomy.
_competency_taxonomy = get_model("competency_taxonomy")
if _competency_taxonomy:
    post_save.connect(  # pragma: no cover
        on_taxonomy_saved_txn, sender=_competency_taxonomy
    )


def on_object_tag_saved_txn(*args, **kwargs):
    """
    Handle external_id saves in the middle of a transaction.

    Handle saves in the middle of a transaction.
    If this gets fired before the transaction commits, the task may try to
    query an id that doesn't exist yet and throw an error. This should postpone
    queuing the Celery task until after the transaction is committed.
    """

    def on_object_tag_saved(sender, instance, **kwargs):  # pragma: no cover
        """
        Receives post save signal and queues the dump job.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = ObjectTagSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

        on_object_tag_deleted(sender, instance, **kwargs)

    transaction.on_commit(lambda: on_object_tag_saved(*args, **kwargs))


def on_object_tag_deleted(  # pylint: disable=unused-argument  # pragma: no cover
    sender, instance, **kwargs
):
    """
    Receives post save signal and queues the dump job.
    """
    # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
    from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
        dump_course_to_clickhouse,
    )

    CourseOverview = get_model("course_overviews")
    if CourseOverview:
        try:
            CourseOverview.objects.get(id=instance.object_id)
            dump_course_to_clickhouse.delay(instance.object_id)
        except (CourseOverview.DoesNotExist, InvalidKeyError):
            pass


# Connect the ExternalId.post_save signal handler only if we have a model to attach to.
# (prevents celery errors during tests)
_object_tag = get_model("object_tag")
if _object_tag:  # pragma: no cover
    post_save.connect(on_object_tag_saved_txn, sender=_object_tag)
    post_delete.connect(on_object_tag_deleted, sender=_object_tag)


def on_catalog_pathway_deleted(  # pylint: disable=unused-argument
    sender, instance, **kwargs
):
    """
    Receives post delete signal for CatalogPathway and queues a tombstone dump on commit.
    """
    # Django clears instance.pk after post_delete, so the id is read now, not in on_commit.
    object_id = str(instance.id)

    def queue_tombstone():
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = CatalogPathwayTombstoneSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=object_id,
        )

    transaction.on_commit(queue_tombstone, robust=True)


def on_catalog_pathway_saved_txn(*args, **kwargs):
    """
    Handle catalog_pathway saves in the middle of a transaction.

    Handle saves in the middle of a transaction.
    If this gets fired before the transaction commits, the task may try to
    query an id that doesn't exist yet and throw an error. This should postpone
    queuing the Celery task until after the transaction is committed.
    """

    def on_catalog_pathway_saved(  # pylint: disable=unused-argument  # pragma: no cover
        sender, instance, **kwargs
    ):
        """
        Receives post save signal and queues the dump job.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = CatalogPathwaySink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(lambda: on_catalog_pathway_saved(*args, **kwargs))


# Connect the CatalogPathway.post_save signal handler only if we have a model to attach to.
# (prevents celery errors during tests)
_catalog_pathway = get_model("catalog_pathway")
if _catalog_pathway:  # pragma: no cover
    post_save.connect(on_catalog_pathway_saved_txn, sender=_catalog_pathway)
    post_delete.connect(on_catalog_pathway_deleted, sender=_catalog_pathway)


def on_pathway_enrollment_saved_txn(*args, **kwargs):
    """
    Handle pathway_enrollment saves in the middle of a transaction.

    Handle saves in the middle of a transaction.
    If this gets fired before the transaction commits, the task may try to
    query an id that doesn't exist yet and throw an error. This should postpone
    queuing the Celery task until after the transaction is committed.
    """

    def on_pathway_enrollment_saved(  # pylint: disable=unused-argument  # pragma: no cover
        sender, instance, **kwargs
    ):
        """
        Receives post save signal and queues the dump job.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = PathwayEnrollmentSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(lambda: on_pathway_enrollment_saved(*args, **kwargs))


# Connect the PathwayEnrollment.post_save signal handler only if we have a model to attach to.
# (prevents celery errors during tests)
_pathway_enrollment = get_model("pathway_enrollment")
if _pathway_enrollment:  # pragma: no cover
    post_save.connect(on_pathway_enrollment_saved_txn, sender=_pathway_enrollment)


def on_student_competency_status_saved_txn(*args, **kwargs):
    """
    Handle student_competency_status saves in the middle of a transaction.

    openedx-core sends post_save for a raise before its transaction commits, so a
    dump queued right away could read the old status. A rolled-back raise is never
    queued. If queuing fails, the error is logged and the row needs a backfill.
    """

    def on_student_competency_status_saved(  # pylint: disable=unused-argument  # pragma: no cover
        sender, instance, **kwargs
    ):
        """
        Receives post save signal and queues the dump job.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        sink = StudentCompetencyStatusSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(
        lambda: on_student_competency_status_saved(*args, **kwargs), robust=True
    )


# Connect the StudentCompetencyStatus.post_save signal handler only if we have a model to attach to.
# (prevents celery errors during tests)
_student_competency_status = get_model("student_competency_status")
if _student_competency_status:  # pragma: no cover
    post_save.connect(
        on_student_competency_status_saved_txn, sender=_student_competency_status
    )


def on_student_competency_course_status_saved_txn(*args, **kwargs):
    """
    Handle student_competency_course_status saves in the middle of a transaction.

    Deferred to the commit for the same reasons as student_competency_status saves.
    Only rows the sink dumps (course-level groups) are queued.
    """

    def on_student_competency_course_status_saved(  # pylint: disable=unused-argument
        sender, instance, **kwargs
    ):
        """
        Receives post save signal and queues the dump job.
        """
        # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
        from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
            dump_data_to_clickhouse,
        )

        # The rollup saves every group level; checking the sink first spares the group
        # lookup, and the broker message, on installs that don't sink these rows.
        if not StudentCompetencyCourseStatusSink.is_enabled():
            return
        if not StudentCompetencyCourseStatusSink.is_course_level(instance):
            return

        sink = StudentCompetencyCourseStatusSink(None, None)
        dump_data_to_clickhouse.delay(
            sink_module=sink.__module__,
            sink_name=sink.__class__.__name__,
            object_id=str(instance.id),
        )

    transaction.on_commit(
        lambda: on_student_competency_course_status_saved(*args, **kwargs),
        robust=True,
    )


# Connect the StudentCompetencyCriteriaGroupStatus (course status) post_save signal handler only if we have a
# model to attach to. (prevents celery errors during tests)
_student_competency_course_status = get_model("student_competency_course_status")
if _student_competency_course_status:  # pragma: no cover
    post_save.connect(
        on_student_competency_course_status_saved_txn,
        sender=_student_competency_course_status,
    )


def _queue_dump(sink_class, object_id):
    """Queue a dump of ``object_id`` for ``sink_class``."""
    # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
    from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
        dump_data_to_clickhouse,
    )

    dump_data_to_clickhouse.delay(
        sink_module=sink_class.__module__,
        sink_name=sink_class.__name__,
        object_id=str(object_id),
    )


def on_competency_criterion_saved_txn(
    sender, instance, **kwargs
):  # pylint: disable=unused-argument
    """
    Handle CompetencyCriterion saves by re-dumping the criterion.

    Deferred to the commit, like the learner status sinks, so the dump reads the committed row.
    If queuing fails, the error is logged and the row needs a backfill.
    """
    transaction.on_commit(
        lambda: _queue_dump(CompetencyCriterionSink, instance.id), robust=True
    )


_competency_criterion = get_model("competency_criterion")
if _competency_criterion:  # pragma: no cover
    post_save.connect(on_competency_criterion_saved_txn, sender=_competency_criterion)


def on_competency_rule_profile_saved_txn(
    sender, instance, **kwargs
):  # pylint: disable=unused-argument
    """
    Handle CompetencyRuleProfile saves by re-dumping every criterion that uses the profile.

    The criterion sink stores each criterion's effective rule, so a profile's new rule only
    reaches ClickHouse through its criteria. Learner rows don't carry the rule and aren't touched.
    One task dumps all of the profile's criteria in batched inserts: the system default profile
    can cover most criteria on a site. If the task fails, the criteria not yet sent keep the old
    rule until a backfill of competency_criterion.
    """
    # import here, because signal is registered at startup, but items in tasks are not yet able to be loaded
    from platform_plugin_aspects.tasks import (  # pylint: disable=import-outside-toplevel
        dump_competency_rule_profile_criteria_to_clickhouse,
    )

    transaction.on_commit(
        lambda: dump_competency_rule_profile_criteria_to_clickhouse.delay(
            rule_profile_id=instance.id
        ),
        robust=True,
    )


_competency_rule_profile = get_model("competency_rule_profile")
if _competency_rule_profile:  # pragma: no cover
    post_save.connect(
        on_competency_rule_profile_saved_txn, sender=_competency_rule_profile
    )


def on_student_competency_criterion_status_saved_txn(
    sender, instance, **kwargs
):  # pylint: disable=unused-argument
    """
    Handle StudentCompetencyCriterionStatus saves: a learner's status on a criterion was created or raised.

    openedx-core writes these inside the grade's transaction, so the dump waits for the commit.
    If queuing fails, the error is logged and the row needs a backfill.
    """
    transaction.on_commit(
        lambda: _queue_dump(StudentCompetencyCriterionStatusSink, instance.id),
        robust=True,
    )


_student_competency_criterion_status = get_model("student_competency_criterion_status")
if _student_competency_criterion_status:  # pragma: no cover
    post_save.connect(
        on_student_competency_criterion_status_saved_txn,
        sender=_student_competency_criterion_status,
    )

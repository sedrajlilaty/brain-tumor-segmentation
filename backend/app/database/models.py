"""Core research records for the optional PostgreSQL persistence layer."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Double, FetchedValue, ForeignKey, ForeignKeyConstraint, Index, LargeBinary, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .session import Base


class ResearchRecord:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(ResearchRecord, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("state IN ('active', 'disabled')", name="state"),
        CheckConstraint("(state = 'disabled') = (deactivated_at IS NOT NULL)", name="deactivation"),
    )

    state: Mapped[str] = mapped_column(Text, server_default="active")
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    memberships: Mapped[list["ProjectMembership"]] = relationship(
        back_populates="user", passive_deletes="all"
    )


class ExternalIdentity(Base):
    __tablename__ = "external_identities"
    __table_args__ = (
        UniqueConstraint("issuer", "subject"),
        UniqueConstraint("id", "user_id"),
        CheckConstraint("issuer ~ '^https://[!-~]+$' AND subject ~ '^[ -~]+$'", name="ascii_identity"),
        CheckConstraint("revoked_at >= created_at", name="revocation"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    issuer: Mapped[str] = mapped_column(String(512))
    subject: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint("octet_length(digest) = 32", name="digest_length"),
        CheckConstraint("created_at <= last_activity_at AND last_activity_at < expires_at", name="lifetime"),
        CheckConstraint("revoked_at >= created_at", name="revocation"),
        ForeignKeyConstraint(
            ["identity_id", "user_id"], ["external_identities.id", "external_identities.user_id"],
            ondelete="RESTRICT",
        ),
    )

    digest: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    identity_id: Mapped[UUID] = mapped_column(index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthTransaction(Base):
    __tablename__ = "auth_transactions"
    __table_args__ = (
        CheckConstraint("octet_length(state_digest) = 32 AND octet_length(browser_digest) = 32", name="digest_lengths"),
        CheckConstraint("created_at < expires_at", name="lifetime"),
    )

    state_digest: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    browser_digest: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[str] = mapped_column(String(43))
    verifier: Mapped[str] = mapped_column(String(43))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ResearchProject(ResearchRecord, Base):
    __tablename__ = "research_projects"
    __table_args__ = (
        UniqueConstraint("code"),
        CheckConstraint("code <> '' AND code = btrim(code)", name="code"),
        CheckConstraint("btrim(label) <> ''", name="label"),
        CheckConstraint("state IN ('active', 'archived')", name="state"),
        CheckConstraint("(state = 'archived') = (archived_at IS NOT NULL)", name="archive"),
    )

    code: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    memberships: Mapped[list["ProjectMembership"]] = relationship(
        back_populates="project", passive_deletes="all"
    )
    participants: Mapped[list["Participant"]] = relationship(
        back_populates="project", passive_deletes="all"
    )


class ProjectMembership(ResearchRecord, Base):
    __tablename__ = "project_memberships"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id"),
        Index(None, "user_id", "project_id"),
        CheckConstraint("role IN ('owner', 'researcher', 'viewer')", name="role"),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("research_projects.id", ondelete="RESTRICT"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    role: Mapped[str] = mapped_column(Text)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    project: Mapped[ResearchProject] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship(back_populates="memberships")


class Participant(ResearchRecord, Base):
    __tablename__ = "research_participants"
    __table_args__ = (
        UniqueConstraint("project_id", "pseudonym"),
        UniqueConstraint("project_id", "id"),
        CheckConstraint("pseudonym <> '' AND pseudonym = btrim(pseudonym)", name="pseudonym"),
        CheckConstraint("provenance = 'synthetic'", name="provenance"),
        CheckConstraint("state IN ('active', 'archived', 'deletion_pending')", name="state"),
        CheckConstraint("(state = 'active') = (archived_at IS NULL)", name="archive"),
        CheckConstraint(
            "(state = 'deletion_pending') = (deletion_pending_at IS NOT NULL) "
            "AND (deletion_pending_at IS NULL OR deletion_pending_at >= archived_at)",
            name="deletion_pending",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(ForeignKey("research_projects.id", ondelete="RESTRICT"))
    pseudonym: Mapped[str] = mapped_column(Text, default=lambda: uuid4().hex)
    provenance: Mapped[str] = mapped_column(Text, server_default="synthetic")
    state: Mapped[str] = mapped_column(Text, server_default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deletion_pending_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    project: Mapped[ResearchProject] = relationship(back_populates="participants")


class ImagingCase(ResearchRecord, Base):
    __tablename__ = "cases"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "code"),
        ForeignKeyConstraint(
            ["project_id", "participant_id"],
            ["research_participants.project_id", "research_participants.id"],
            ondelete="RESTRICT",
        ),
        Index(None, "project_id", "participant_id"),
        Index(None, "created_by_user_id"),
        CheckConstraint("code <> '' AND code = btrim(code)", name="code"),
        CheckConstraint("state IN ('open', 'archived')", name="state"),
        CheckConstraint("(state = 'archived') = (archived_at IS NOT NULL)", name="archive"),
    )

    project_id: Mapped[UUID]
    participant_id: Mapped[UUID]
    created_by_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    code: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="open")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    participant: Mapped[Participant] = relationship()


class MRIStudy(ResearchRecord, Base):
    __tablename__ = "mri_studies"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "case_id", "ordinal"),
        ForeignKeyConstraint(
            ["project_id", "case_id"], ["cases.project_id", "cases.id"], ondelete="RESTRICT"
        ),
        CheckConstraint("ordinal >= 0", name="ordinal"),
        CheckConstraint("modality = 'MRI'", name="modality"),
    )

    project_id: Mapped[UUID]
    case_id: Mapped[UUID]
    ordinal: Mapped[int]
    modality: Mapped[str] = mapped_column(Text, server_default="MRI")
    case: Mapped[ImagingCase] = relationship()


class MRISeries(ResearchRecord, Base):
    __tablename__ = "mri_series"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "study_id", "ordinal"),
        ForeignKeyConstraint(
            ["project_id", "study_id"], ["mri_studies.project_id", "mri_studies.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("ordinal >= 0", name="ordinal"),
        CheckConstraint("input_profile <> '' AND input_profile = btrim(input_profile)", name="input_profile"),
    )

    project_id: Mapped[UUID]
    study_id: Mapped[UUID]
    ordinal: Mapped[int]
    input_profile: Mapped[str] = mapped_column(Text)
    study: Mapped[MRIStudy] = relationship()


class MRISlice(ResearchRecord, Base):
    __tablename__ = "mri_slices"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "series_id", "ordinal"),
        ForeignKeyConstraint(
            ["project_id", "series_id"], ["mri_series.project_id", "mri_series.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("ordinal >= 0", name="ordinal"),
        CheckConstraint("width > 0", name="width"),
        CheckConstraint("height > 0", name="height"),
        CheckConstraint("channel_count > 0", name="channel_count"),
    )

    project_id: Mapped[UUID]
    series_id: Mapped[UUID]
    ordinal: Mapped[int]
    width: Mapped[int | None]
    height: Mapped[int | None]
    channel_count: Mapped[int | None]
    series: Mapped[MRISeries] = relationship()

class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("model_key", "version"),
        UniqueConstraint("id", "output_schema_version"),
        *(
            CheckConstraint(f"{field} ~ '^[a-z0-9][a-z0-9_.-]{{0,127}}$'", name=field)
            for field in (
                "model_key", "version", "task_type", "input_specification",
                "preprocessing_version", "output_schema_version",
            )
        ),
        CheckConstraint(
            "char_length(architecture) BETWEEN 1 AND 255 AND architecture ~ '^[A-Za-z0-9][A-Za-z0-9 ._()+-]*$' AND architecture = btrim(architecture)",
            name="architecture",
        ),
        CheckConstraint("checkpoint_sha256 ~ '^[0-9a-f]{64}$'", name="checkpoint_digest"),
        CheckConstraint("checkpoint_epoch >= 0", name="checkpoint_epoch"),
        CheckConstraint(
            "(task_type = 'binary_segmentation' AND threshold IS NOT NULL AND threshold > 0 AND threshold < 1) "
            "OR (task_type <> 'binary_segmentation' AND threshold IS NULL)",
            name="threshold",
        ),
        CheckConstraint(
            "output_schema_version <> 'segmentation_metrics_v1' OR task_type = 'binary_segmentation'",
            name="output_task",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    model_key: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(Text)
    task_type: Mapped[str] = mapped_column(Text)
    architecture: Mapped[str] = mapped_column(Text)
    input_specification: Mapped[str] = mapped_column(Text)
    preprocessing_version: Mapped[str] = mapped_column(Text)
    output_schema_version: Mapped[str] = mapped_column(Text)
    checkpoint_sha256: Mapped[str] = mapped_column(Text)
    checkpoint_epoch: Mapped[int | None]
    threshold: Mapped[float | None] = mapped_column(Double)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    __table_args__ = (
        UniqueConstraint("id", "state", "output_schema_version"),
        UniqueConstraint("project_id", "id"),
        ForeignKeyConstraint(
            ["project_id", "slice_id", "input_artifact_id"],
            ["private_artifacts.project_id", "private_artifacts.slice_id", "private_artifacts.id"],
            name="fk_analysis_runs_input_artifact", ondelete="RESTRICT",
        ),
        Index("ix_analysis_runs_input_artifact", "project_id", "slice_id", "input_artifact_id"),
        ForeignKeyConstraint(
            ["project_id", "slice_id"], ["mri_slices.project_id", "mri_slices.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["model_version_id", "output_schema_version"],
            ["model_versions.id", "model_versions.output_schema_version"], ondelete="RESTRICT",
        ),
        Index(None, "project_id", "slice_id", "created_at", "id"),
        Index(None, "model_version_id", "output_schema_version"),
        Index(None, "requested_by_user_id"),
        CheckConstraint("execution_device IN ('cpu', 'cuda')", name="device"),
        CheckConstraint(
            "(state = 'queued' AND started_at IS NULL AND finished_at IS NULL) OR "
            "(state = 'running' AND started_at IS NOT NULL AND finished_at IS NULL) OR "
            "(state IN ('succeeded', 'failed') AND started_at IS NOT NULL AND finished_at IS NOT NULL) OR "
            "(state = 'cancelled' AND finished_at IS NOT NULL)",
            name="state_timestamps",
        ),
        CheckConstraint(
            "isfinite(created_at) AND (started_at IS NULL OR (isfinite(started_at) AND started_at >= created_at)) "
            "AND (finished_at IS NULL OR (isfinite(finished_at) AND finished_at >= coalesce(started_at, created_at)))",
            name="timestamp_order",
        ),
        CheckConstraint(
            "(state = 'failed') = (failure_code IS NOT NULL) AND "
            "(failure_code IS NULL OR failure_code IN ('invalid_input', 'model_unavailable', 'execution_failed'))",
            name="failure_code",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("research_projects.id", ondelete="RESTRICT"))
    slice_id: Mapped[UUID]
    input_artifact_id: Mapped[UUID]
    model_version_id: Mapped[UUID]
    output_schema_version: Mapped[str] = mapped_column(Text)
    requested_by_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    execution_device: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_code: Mapped[str | None] = mapped_column(Text)


class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    __table_args__ = (
        UniqueConstraint("run_id"),
        ForeignKeyConstraint(
            ["run_id", "run_state", "schema_version"],
            ["analysis_runs.id", "analysis_runs.state", "analysis_runs.output_schema_version"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "run_state = 'succeeded' AND schema_version = 'segmentation_metrics_v1'",
            name="schema",
        ),
        CheckConstraint(
            "total_image_pixels = 65536 AND positive_pixels BETWEEN 0 AND total_image_pixels "
            "AND positive_area_percentage = 100.0::double precision * positive_pixels / NULLIF(total_image_pixels, 0) "
            "AND connected_component_count BETWEEN 0 AND positive_pixels",
            name="pixel_totals",
        ),
        CheckConstraint(
            "(positive_pixels = 0 AND connected_component_count = 0 AND largest_component_pixels IS NULL "
            "AND mean_positive_model_score IS NULL) OR "
            "(positive_pixels > 0 AND connected_component_count > 0 AND largest_component_pixels IS NOT NULL "
            "AND largest_component_pixels BETWEEN 1 AND positive_pixels - connected_component_count + 1 "
            "AND mean_positive_model_score IS NOT NULL AND mean_positive_model_score BETWEEN 0 AND maximum_model_score)",
            name="mask_summary",
        ),
        CheckConstraint("maximum_model_score BETWEEN 0 AND 1", name="maximum_score"),
        CheckConstraint(
            "inference_time_ms >= 0 AND inference_time_ms < 'Infinity'::double precision",
            name="inference_time",
        ),
        CheckConstraint(
            "components_truncated = (connected_component_count > 64) AND "
            "valid_segmentation_components_v1(components, connected_component_count, "
            "positive_pixels, largest_component_pixels)",
            name="components",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    run_id: Mapped[UUID]
    publication_xid: Mapped[str | None] = mapped_column(String(20), server_default=FetchedValue())
    run_state: Mapped[str] = mapped_column(Text, server_default="succeeded")
    schema_version: Mapped[str] = mapped_column(Text, server_default="segmentation_metrics_v1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    total_image_pixels: Mapped[int]
    positive_pixels: Mapped[int]
    positive_area_percentage: Mapped[float] = mapped_column(Double)
    connected_component_count: Mapped[int]
    largest_component_pixels: Mapped[int | None]
    maximum_model_score: Mapped[float] = mapped_column(Double)
    mean_positive_model_score: Mapped[float | None] = mapped_column(Double)
    inference_time_ms: Mapped[float] = mapped_column(Double)
    components: Mapped[list[dict[str, int | float]]] = mapped_column(JSONB)
    components_truncated: Mapped[bool]


class PrivateArtifact(Base):
    __tablename__ = "private_artifacts"
    __table_args__ = (
        UniqueConstraint("storage_key"),
        UniqueConstraint("project_id", "slice_id", "id"),
        UniqueConstraint("project_id", "run_id", "kind", "id"),
        ForeignKeyConstraint(
            ["project_id", "slice_id"], ["mri_slices.project_id", "mri_slices.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["project_id", "run_id"], ["analysis_runs.project_id", "analysis_runs.id"],
            name="fk_private_artifacts_run", use_alter=True, ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(kind = 'original_tiff' AND content_type = 'image/tiff' "
            "AND slice_id IS NOT NULL AND run_id IS NULL) OR "
            "(kind IN ('binary_mask', 'flair_image', 'overlay_image', 'probability_map_visualization') "
            "AND content_type = 'image/png' AND slice_id IS NULL AND run_id IS NOT NULL)",
            name="purpose",
        ),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="digest"),
        CheckConstraint("byte_length BETWEEN 1 AND 67108864", name="byte_length"),
        CheckConstraint(
            "state IN ('pending', 'failed', 'verified', 'available', 'delete_requested', 'deleted')",
            name="state",
        ),
        Index(None, "state", "state_changed_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("research_projects.id", ondelete="RESTRICT"))
    slice_id: Mapped[UUID | None]
    run_id: Mapped[UUID | None]
    kind: Mapped[str] = mapped_column(Text)
    storage_key: Mapped[UUID] = mapped_column(server_default=func.gen_random_uuid())
    content_type: Mapped[str] = mapped_column(Text)
    byte_length: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    state: Mapped[str] = mapped_column(Text, server_default="pending")
    state_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AnalysisOutputArtifact(Base):
    __tablename__ = "analysis_output_artifacts"
    __table_args__ = (
        Index(None, "artifact_id"),
        ForeignKeyConstraint(
            ["project_id", "run_id", "role", "artifact_id"],
            ["private_artifacts.project_id", "private_artifacts.run_id", "private_artifacts.kind", "private_artifacts.id"],
            name="fk_analysis_output_artifacts_artifact", ondelete="RESTRICT",
        ),
        CheckConstraint(
            "role IN ('binary_mask', 'flair_image', 'overlay_image', 'probability_map_visualization')",
            name="role",
        ),
    )

    run_id: Mapped[UUID] = mapped_column(ForeignKey("analysis_results.run_id", ondelete="RESTRICT"), primary_key=True)
    role: Mapped[str] = mapped_column(Text, primary_key=True)
    project_id: Mapped[UUID]
    artifact_id: Mapped[UUID]


class ResearchNote(ResearchRecord, Base):
    __tablename__ = "research_notes"
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "case_id"], ["cases.project_id", "cases.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["project_id", "author_user_id"], ["project_memberships.project_id", "project_memberships.user_id"],
            name="fk_research_notes_author", ondelete="RESTRICT",
        ),
        CheckConstraint("octet_length(body) <= 8192 AND body ~ '[^[:space:]]'", name="body"),
        Index(None, "project_id", "case_id", "created_at"),
        Index(None, "project_id", "author_user_id"),
    )

    project_id: Mapped[UUID]
    case_id: Mapped[UUID]
    author_user_id: Mapped[UUID]
    body: Mapped[str] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "actor_user_id"], ["project_memberships.project_id", "project_memberships.user_id"],
            name="fk_audit_events_actor", ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(actor_kind = 'human' AND actor_user_id IS NOT NULL) OR "
            "(actor_kind = 'system' AND actor_user_id IS NULL)",
            name="actor",
        ),
        CheckConstraint(
            "(event_type IN ('research_entity_created', 'research_entity_archived') "
            "AND subject_kind IN ('project', 'participant', 'case', 'study', 'series', 'slice')) OR "
            "(event_type IN ('analysis_requested', 'analysis_published') AND subject_kind = 'analysis_run') OR "
            "(event_type IN ('artifact_accessed', 'artifact_state_changed') AND subject_kind = 'artifact') OR "
            "(event_type IN ('membership_changed', 'authorization_changed') AND subject_kind = 'membership') OR "
            "(event_type IN ('note_created', 'note_edited', 'note_archived') AND subject_kind = 'note')",
            name="event_subject",
        ),
        CheckConstraint("isfinite(created_at)", name="created_at"),
        Index(None, "project_id", "created_at", "id"),
        Index(None, "project_id", "actor_user_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("research_projects.id", ondelete="RESTRICT"))
    actor_kind: Mapped[str] = mapped_column(Text)
    actor_user_id: Mapped[UUID | None]
    event_type: Mapped[str] = mapped_column(Text)
    subject_kind: Mapped[str] = mapped_column(Text)
    subject_id: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

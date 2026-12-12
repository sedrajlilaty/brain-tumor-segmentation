"""Typed authorization vocabulary; database strings never confer authority directly."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class Role(StrEnum):
    OWNER = "owner"
    RESEARCHER = "researcher"
    VIEWER = "viewer"


class Permission(StrEnum):
    PROJECT_READ = "project:read"
    PROJECT_EDIT = "project:edit"
    MEMBERSHIP_READ_OWN = "membership:read_own"
    MEMBERSHIP_ADMIN = "membership:admin"
    RESEARCH_READ = "research:read"
    RESEARCH_WRITE = "research:write"
    ARTIFACT_READ = "artifact:read"
    ARTIFACT_REGISTER = "artifact:register"
    ANALYSIS_READ = "analysis:read"
    ANALYSIS_SUBMIT = "analysis:submit"
    ANALYSIS_CANCEL = "analysis:cancel"
    NOTE_READ = "note:read"
    NOTE_WRITE = "note:write"
    AUDIT_READ = "audit:read"
    ARCHIVE = "archive"


@dataclass(frozen=True)
class Principal:
    user_id: UUID


@dataclass(frozen=True)
class ProjectAccess:
    principal: Principal
    project_id: UUID
    role: Role
    project_archived: bool

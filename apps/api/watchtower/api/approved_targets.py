from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from watchtower.dependencies import get_current_session, require_csrf
from watchtower.repositories.approved_targets import ApprovedTargetRepository
from watchtower.schemas import MonitorState
from watchtower.security.targets import Origin, destination, normalize_host


router = APIRouter(prefix="/api/v1/approved-targets", tags=["Target Security"])
# Session resolution already verifies the configured operator against the account in PostgreSQL.
Admin = Annotated[dict, Depends(get_current_session)]
AdminWrite = Annotated[dict, Depends(require_csrf)]


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    host: str = Field(min_length=1, max_length=253)
    protocol: Literal["http", "https"]
    port: int = Field(ge=1, le=65535)
    description: str = Field(default="", max_length=1000)
    enabled: bool = True

    @field_validator("host")
    @classmethod
    def canonical_host(cls, value):
        return normalize_host(value)


def repository(request: Request):
    return request.app.state.approved_targets


Repo = Annotated[ApprovedTargetRepository, Depends(repository)]


def lookup(repo, target_id):
    rows = repo.read(target_id)
    if not rows:
        raise HTTPException(404, "Approval not found.")
    return rows[0]


def validate_private(protocol, host, port):
    if destination(Origin(protocol, host, port))[0] != "PRIVATE":
        raise HTTPException(422, "Only private destinations need approval.")


@router.get("")
def list_approvals(session: Admin, repo: Repo):
    return repo.read()


@router.get("/{target_id}")
def get_approval(target_id: int, session: Admin, repo: Repo):
    return lookup(repo, target_id)


@router.get("/{target_id}/monitors")
def associated_monitors(target_id: int, session: Admin, repo: Repo):
    return lookup(repo, target_id)["monitors"]


@router.post("", status_code=201)
def create_approval(body: Approval, session: AdminWrite, repo: Repo):
    validate_private(body.protocol, body.host, body.port)
    return {"id": repo.save(body.model_dump())}


@router.put("/{target_id}")
def replace_approval(target_id: int, body: Approval, session: AdminWrite, repo: Repo):
    validate_private(body.protocol, body.host, body.port)
    if repo.save(body.model_dump(), target_id) is None:
        raise HTTPException(404, "Approval not found.")
    return {"id": target_id}


@router.patch("/{target_id}")
def change_state(target_id: int, body: MonitorState, session: AdminWrite, repo: Repo):
    if body.enabled:
        row = lookup(repo, target_id)
        validate_private(row["protocol"], row["host"], row["port"])
    if repo.save(body.model_dump(), target_id) is None:
        raise HTTPException(404, "Approval not found.")
    return {"id": target_id}


@router.delete("/{target_id}", status_code=204)
def remove_approval(target_id: int, session: AdminWrite, repo: Repo):
    if not repo.remove(target_id):
        raise HTTPException(404, "Approval not found.")

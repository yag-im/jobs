import logging
from http import HTTPStatus
from typing import Any

import httpx2

from jobs.jobs.misc import JobException
from jobs.services.clients.yagsvc.yagsvc_client import Client
from jobs.services.clients.yagsvc.yagsvc_client.api.jukebox import get_cluster_state as _get_cluster_state
from jobs.services.clients.yagsvc.yagsvc_client.api.jukebox import scale_cluster as _scale_cluster
from jobs.services.clients.yagsvc.yagsvc_client.api.jukebox import stop_container as _stop_container
from jobs.services.clients.yagsvc.yagsvc_client.api.jukebox import sync_cluster_state as _sync_cluster_state
from jobs.services.clients.yagsvc.yagsvc_client.api.session import close_session as _close_session
from jobs.services.clients.yagsvc.yagsvc_client.api.session import get_sessions as _get_sessions
from jobs.services.clients.yagsvc.yagsvc_client.models import (
    ClusterStateResponseDTO,
    GetSessionsResponseDTO,
    ProblemDetail,
)
from jobs.services.clients.yagsvc.yagsvc_client.types import Response
from jobs.settings import settings

_JUKEBOX_TIMEOUT = httpx2.Timeout(connect=3, read=120, write=30, pool=10)
_SESSION_TIMEOUT = httpx2.Timeout(connect=3, read=10, write=10, pool=10)
_PROBLEM_MEDIA_TYPES = ("application/problem+json", "application/json")
_PROBLEM_STD_MEMBERS = ("type", "title", "status", "detail", "instance")
_MAX_FALLBACK_DETAIL_LEN = 512

# RFC 9457 problem types emitted by yagsvc
PROBLEM_NODE_NOT_FOUND = "node-not-found"
PROBLEM_CONTAINER_NOT_FOUND = "container-not-found"

log = logging.getLogger("jobs.yagsvc")


class YagsvcProblem(JobException):
    """Error response of yagsvc, represented as an RFC 9457 problem document."""

    def __init__(self, problem: ProblemDetail) -> None:
        self.problem = problem
        message = f"{problem.status} {problem.type_}: {problem.title}"
        if isinstance(problem.detail, str):
            message += f" - {problem.detail}"
        super().__init__(code=problem.status, message=message)

    @property
    def type(self) -> str:
        return self.problem.type_

    @property
    def status(self) -> int:
        return self.problem.status


def _str_member(data: dict[str, Any], key: str) -> str | None:
    # RFC 9457 §3.1: a standard member whose value has the wrong type MUST be ignored
    value = data.get(key)
    return value if isinstance(value, str) else None


def parse_problem(response: httpx2.Response) -> ProblemDetail:
    media_type = response.headers.get("content-type", "").partition(";")[0].strip().lower()
    data: Any = None
    if media_type in _PROBLEM_MEDIA_TYPES:
        try:
            data = response.json()
        except ValueError:
            data = None

    if isinstance(data, dict):
        problem = ProblemDetail(
            type_=_str_member(data, "type") or "about:blank",
            title=_str_member(data, "title") or response.reason_phrase,
            # the HTTP status code is authoritative over the "status" member (RFC 9457 §3.1.2)
            status=response.status_code,
            detail=_str_member(data, "detail"),
            instance=_str_member(data, "instance"),
        )
        problem.additional_properties = {k: v for k, v in data.items() if k not in _PROBLEM_STD_MEMBERS}
        return problem

    # not a problem document (e.g. an error page of a proxy in front of yagsvc)
    return ProblemDetail(
        type_="about:blank",
        title=response.reason_phrase,
        status=response.status_code,
        detail=response.text[:_MAX_FALLBACK_DETAIL_LEN] or None,
    )


def _raise_for_problem(response: httpx2.Response) -> None:
    # runs before the generated client parses the body, so malformed/undocumented error responses can't break parsing
    if response.is_error:
        response.read()
        raise YagsvcProblem(parse_problem(response))


def _client(timeout: httpx2.Timeout, *, transport: httpx2.BaseTransport | None = None) -> Client:
    return Client(
        base_url=str(settings.yagsvc_url),
        timeout=timeout,
        httpx_args={"event_hooks": {"response": [_raise_for_problem]}, "transport": transport},
    )


def _unexpected(resp: Response[Any]) -> JobException:
    return JobException(code=resp.status_code, message=f"unexpected yagsvc response: {resp.status_code}")


def _expect_status(resp: Response[Any], status: HTTPStatus) -> None:
    if resp.status_code != status:
        raise _unexpected(resp)


def _expect_parsed[T](resp: Response[Any], model: type[T]) -> T:
    if resp.status_code != HTTPStatus.OK or not isinstance(resp.parsed, model):
        raise _unexpected(resp)
    return resp.parsed


def get_cluster_state() -> ClusterStateResponseDTO:
    with _client(_JUKEBOX_TIMEOUT) as client:
        return _expect_parsed(_get_cluster_state.sync_detailed(client=client), ClusterStateResponseDTO)


def stop_container(node_id: str, container_id: str) -> None:
    try:
        with _client(_JUKEBOX_TIMEOUT) as client:
            resp = _stop_container.sync_detailed(node_id=node_id, container_id=container_id, client=client)
    except YagsvcProblem as e:
        if e.type in (PROBLEM_NODE_NOT_FOUND, PROBLEM_CONTAINER_NOT_FOUND):
            # node (e.g. decommissioned) or container is already gone, so there's nothing to stop
            log.warning("%s, treating container %s on node %s as stopped", e.type, container_id, node_id)
            return
        raise
    _expect_status(resp, HTTPStatus.NO_CONTENT)


def scale_cluster() -> None:
    with _client(_JUKEBOX_TIMEOUT) as client:
        _expect_status(_scale_cluster.sync_detailed(client=client), HTTPStatus.NO_CONTENT)


def sync_cluster() -> None:
    with _client(_JUKEBOX_TIMEOUT) as client:
        _expect_status(_sync_cluster_state.sync_detailed(client=client), HTTPStatus.NO_CONTENT)


def get_sessions() -> GetSessionsResponseDTO:
    with _client(_SESSION_TIMEOUT) as client:
        return _expect_parsed(_get_sessions.sync_detailed(client=client), GetSessionsResponseDTO)


def close_session(session_id: str) -> None:
    with _client(_SESSION_TIMEOUT) as client:
        _expect_status(_close_session.sync_detailed(session_id=session_id, client=client), HTTPStatus.OK)

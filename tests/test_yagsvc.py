import functools
from typing import Any, Callable

import httpx2
import pytest

from jobs.jobs.misc import JobException
from jobs.services import yagsvc

PROBLEM_JSON = "application/problem+json"


@pytest.fixture
def respond(monkeypatch: pytest.MonkeyPatch) -> Callable[..., list[httpx2.Request]]:
    """Make yagsvc reply with the given response; returns the list of captured requests."""

    def install(status: int, *, json: Any = None, text: str | None = None, content_type: str | None = None):
        requests: list[httpx2.Request] = []

        def handler(request: httpx2.Request) -> httpx2.Response:
            requests.append(request)
            if json is not None:
                resp = httpx2.Response(status, json=json)
            else:
                resp = httpx2.Response(status, text=text or "")
            if content_type:
                resp.headers["content-type"] = content_type
            return resp

        monkeypatch.setattr(
            yagsvc, "_client", functools.partial(yagsvc._client, transport=httpx2.MockTransport(handler))
        )
        return requests

    return install


@pytest.mark.unit
class TestStopContainer:
    def test_ok(self, respond):
        requests = respond(204)
        yagsvc.stop_container("n1", "c1")
        assert requests[0].url.path == "/jukebox/nodes/n1/containers/c1/stop"

    @pytest.mark.parametrize(
        "problem",
        [
            {"type": "node-not-found", "title": "Node not found", "status": 404, "node_id": "n1"},
            {"type": "container-not-found", "title": "Container not found", "status": 404, "container_id": "c1"},
        ],
    )
    def test_gone_node_or_container_is_treated_as_stopped(self, respond, problem):
        respond(404, json=problem, content_type=PROBLEM_JSON)
        yagsvc.stop_container("n1", "c1")

    def test_other_problem_raises(self, respond):
        respond(
            502,
            json={"type": "docker-api-failed", "title": "Docker API request failed", "status": 502, "detail": "boom"},
            content_type=PROBLEM_JSON,
        )
        with pytest.raises(yagsvc.YagsvcProblem) as exc:
            yagsvc.stop_container("n1", "c1")
        assert exc.value.type == "docker-api-failed"
        assert exc.value.status == exc.value.code == 502
        assert exc.value.problem.detail == "boom"
        assert str(exc.value) == "502 docker-api-failed: Docker API request failed - boom"

    def test_unexpected_success_status_raises(self, respond):
        respond(200, json="ok")
        with pytest.raises(JobException) as exc:
            yagsvc.stop_container("n1", "c1")
        assert not isinstance(exc.value, yagsvc.YagsvcProblem)
        assert exc.value.code == 200


@pytest.mark.unit
class TestProblemParsing:
    def test_extension_members_are_kept(self, respond):
        errors = [{"name": "session_id", "reason": "too short"}]
        respond(
            422,
            json={"type": "validation", "title": "Unprocessable Content", "status": 422, "errors": errors},
            content_type=PROBLEM_JSON,
        )
        with pytest.raises(yagsvc.YagsvcProblem) as exc:
            yagsvc.close_session("x")
        assert exc.value.type == "validation"
        assert exc.value.problem["errors"] == errors

    def test_invalid_members_are_ignored_and_http_status_wins(self, respond):
        respond(500, json={"type": 1, "title": None, "status": 418, "detail": ["x"]}, content_type=PROBLEM_JSON)
        with pytest.raises(yagsvc.YagsvcProblem) as exc:
            yagsvc.get_sessions()
        assert exc.value.type == "about:blank"
        assert exc.value.problem.title == "Internal Server Error"
        assert exc.value.status == 500
        assert exc.value.problem.detail is None

    @pytest.mark.parametrize(
        ("body", "content_type"),
        [
            ("<html>Bad Gateway</html>", "text/html"),
            ("{not json", PROBLEM_JSON),
        ],
    )
    def test_non_problem_body_raises_generic_problem(self, respond, body, content_type):
        respond(502, text=body, content_type=content_type)
        with pytest.raises(yagsvc.YagsvcProblem) as exc:
            yagsvc.get_cluster_state()
        assert exc.value.type == "about:blank"
        assert exc.value.status == 502
        assert exc.value.problem.title == "Bad Gateway"
        assert exc.value.problem.detail == body


@pytest.mark.unit
class TestGetSessions:
    def test_ok(self, respond):
        respond(
            200,
            json={
                "sessions": [
                    {
                        "id": "s1",
                        "app_release_uuid": "app-1",
                        "user_id": 1,
                        "container": None,
                        "updated": "2026-11-28T03:00:00Z",
                        "ws_conn": {"id": "ws1", "consumer_id": "c", "producer_id": "p"},
                        "status": "paused",
                    }
                ]
            },
        )
        sessions = yagsvc.get_sessions().sessions
        assert [(s.id, s.status) for s in sessions] == [("s1", "paused")]


@pytest.mark.unit
@pytest.mark.parametrize(
    ("call", "read_timeout"),
    [
        (yagsvc.get_sessions, 10),
        (lambda: yagsvc.close_session("s1"), 10),
        (yagsvc.get_cluster_state, 120),
        (lambda: yagsvc.stop_container("n1", "c1"), 120),
    ],
)
def test_session_calls_use_shorter_timeout(respond, call, read_timeout):
    requests = respond(500, json={"type": "internal-server", "title": "x", "status": 500})
    with pytest.raises(yagsvc.YagsvcProblem):
        call()
    assert requests[0].extensions["timeout"]["read"] == read_timeout

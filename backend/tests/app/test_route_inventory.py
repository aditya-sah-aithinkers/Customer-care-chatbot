"""Every registered route is an operator route or listed as public (u5: FR8.1; BR2.4; NFR5.6).

A route added later without being classified fails here and names itself. FastAPI 0.165
keeps included routers as wrapped entries in `app.routes`, so the routes are listed through
the public `iter_route_contexts`, which yields each route with its full path.
"""

from fastapi import FastAPI
from fastapi.routing import APIRoute, Mount, iter_route_contexts

from app.main import app
from app.operator_auth import DOCS_PATHS, OPERATOR_PATHS, PUBLIC_PATHS, require_operator


def routes(application):
    """(full path, route) for every route; the static UI mount serves files only."""
    return [
        (context.path, context.route)
        for context in iter_route_contexts(application.routes)
        if not isinstance(context.original_route, Mount)
    ]


def unclassified(application):
    known = set(OPERATOR_PATHS) | set(PUBLIC_PATHS) | set(DOCS_PATHS)
    return sorted({path for path, _ in routes(application)} - known)


def test_every_route_is_classified():
    assert unclassified(app) == []


def test_a_new_unlisted_route_is_caught_by_name():
    probe = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    probe.router.routes.extend(app.router.routes)

    @probe.post("/api/new-admin-thing")
    async def new_admin_thing():
        return {}

    assert unclassified(probe) == ["/api/new-admin-thing"]


def test_every_operator_route_is_registered_and_guarded():
    registered = [(path, route) for path, route in routes(app) if isinstance(route, APIRoute)]
    paths = {path for path, _ in registered}
    for path in OPERATOR_PATHS:
        assert path in paths, f"{path} is listed as operator but not registered"
    for path, route in registered:
        guards = [dep.call for dep in route.dependant.dependencies]
        if path in OPERATOR_PATHS:
            assert require_operator in guards, f"{path} has no require_operator"
        else:
            assert require_operator not in guards, f"public {path} asks for a token"


def test_the_lists_do_not_overlap_and_the_status_route_is_public():
    assert not set(OPERATOR_PATHS) & set(PUBLIC_PATHS)
    assert "/api/operator/status" in PUBLIC_PATHS
    assert {"/api/chat/start", "/api/chat/stream", "/health/ready"} <= set(PUBLIC_PATHS)

"""/user/... and /admin/...: the pages of the accounts (log in, sign up, log out) and the panel of
the admins are made by the auth service. The gateway passes the requests on with our cookie only,
and gives back the answer as it is: the HTML, the cookie that the login sets, the redirects.

It also says who the cookie is (who_is), for Grafana and the questions to the language model.
"""

from http import HTTPStatus

import httpx
from aireuskadi_http import problem
from fastapi import APIRouter, Request

from api_gateway.rate_limit import person_of
from api_gateway.relay import headers_to_send, relay

router = APIRouter(include_in_schema=False)

# The cookie with the JWT, set by the auth service at the login.
# __Host-: the browser keeps it only with this name, for path / and over https, so that no other
# name under the domain can set or replace it. Security fix by Claude (audit 2026-11-26).
COOKIE = "__Host-aireuskadi_session"
# The biggest body of a request to the accounts: their forms are a few hundred bytes. The body is
# kept in memory before it is passed on, and anyone can send one, so a bigger one is refused.
MAX_FORM_BYTES = 64 * 1024


def our_cookie(request: Request) -> dict:
    """The Cookie header with only our cookie, or nothing if the browser has none."""
    value = request.cookies.get(COOKIE)
    if value is None:
        return {}
    return {"cookie": f"{COOKIE}={value}"}


# Security fix by Claude (audit 2026-11-26).
async def small_body(request: Request) -> bytes | None:
    """The body of the request, or None if it is bigger than MAX_FORM_BYTES. It is read in pieces
    and left as soon as it passes the limit: whatever its method, and whether its length was said
    before or not (a body sent in pieces does not say it)."""
    body = b""
    async for piece in request.stream():
        body += piece
        if len(body) > MAX_FORM_BYTES:
            return None
    return body


async def who_is(request: Request) -> dict | None:
    """Who the cookie is, as the auth service says: {"username": ..., "is_admin": ...}, or None
    (no cookie, a bad one, or no service). The auth service reads the account every time, so a
    deleted account or a removed admin is out at once."""
    cookie = our_cookie(request)
    auth = getattr(request.app.state, "auth", None)
    if not cookie or auth is None:
        return None
    try:
        answer = await auth.get("/me", headers=cookie)
        if answer.status_code == 200:
            user = answer.json()
            if isinstance(user["username"], str):
                return {"username": user["username"], "is_admin": user.get("is_admin") is True}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        pass  # not the answer of a working auth service: nobody
    return None


# /user and /admin, and everything under them (/user/login, /user/signup, /admin/users/3/admin...).
@router.api_route("/user", methods=["GET", "POST"])
@router.api_route("/user/{path:path}", methods=["GET", "POST"])
@router.api_route("/admin", methods=["GET", "POST"])
@router.api_route("/admin/{path:path}", methods=["GET", "POST"])
async def accounts(request: Request):
    body = await small_body(request)
    if body is None:
        return problem(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "The form is too big.")
    # A few sign-ups per person and hour: a script must not make accounts by the thousand, nor try
    # names to learn which exist.
    signing_up = request.method == "POST" and request.url.path == "/user/signup"
    if signing_up and not request.app.state.signup_limit.allows(person_of(request)):
        return problem(HTTPStatus.TOO_MANY_REQUESTS, "Too many sign-ups: try again later.")
    headers = headers_to_send(request)
    headers.update(our_cookie(request))
    # Who the person is (the address that the tunnel says): the auth service counts the failed
    # logins per person and name, so that nobody can lock someone else's account.
    headers["x-person"] = person_of(request)
    return await relay(request.app.state.auth, request, headers, body)

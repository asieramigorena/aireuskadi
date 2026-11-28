"""/grafana/: Grafana behind the gateway, only for admins.

Grafana runs in "auth proxy" mode: it has no login of its own and trusts the name in the header
X-WEBAUTH-USER. Only the gateway can reach Grafana (they share a network that nothing else is on),
and the gateway always sets that header itself, after asking the auth service who the cookie is.
The rest of the request goes to Grafana unchanged, except our cookie: the JWT never leaves the
gateway for Grafana.
"""

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from api_gateway.admin import COOKIE, who_is
from api_gateway.relay import headers_to_send, relay

router = APIRouter(include_in_schema=False)


@router.api_route("/grafana/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def grafana(request: Request, path: str):
    # Only an admin: anyone else (or nobody, or the auth service down) goes to the login.
    who = await who_is(request)
    if who is None or not who["is_admin"]:
        return RedirectResponse("/admin", status_code=303)

    headers = headers_to_send(request)
    # The cookies of Grafana go on; ours does not.
    cookies = [f"{key}={value}" for key, value in request.cookies.items() if key != COOKIE]
    if cookies:
        headers["cookie"] = "; ".join(cookies)
    headers["x-webauth-user"] = who["username"]
    response = await relay(request.app.state.grafana, request, headers)
    # Security fix by Claude (audit 2026-11-15): Grafana shares the site, so an answer of it could
    # set or replace our cookie; only the auth service sets that one.
    response.raw_headers = [
        (key, value)
        for key, value in response.raw_headers
        if not (key == b"set-cookie" and COOKIE.encode() in value)
    ]
    return response

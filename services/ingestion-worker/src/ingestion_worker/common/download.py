"""HTTP download shared by the loaders. Tests replace it with a function that returns bytes."""

import time

import httpx

ATTEMPTS = 3
WAIT_SECONDS = 10


def _request(
    method: str, url: str, client: httpx.Client | None = None, sleep=time.sleep
) -> httpx.Response:
    """Sends the request up to 3 times, with the client given or with one of its own that it
    closes after. A network failure, a 429 or a 5xx of the source is often over in seconds; any
    other answer (a 404) would be the same again, so it is not repeated."""
    http = client or httpx.Client(follow_redirects=True, timeout=60)
    try:
        for _ in range(ATTEMPTS - 1):
            try:
                response = http.request(method, url)
                if response.status_code != 429 and response.status_code < 500:
                    return response
            except httpx.TransportError:
                pass
            sleep(WAIT_SECONDS)
        return http.request(method, url)  # the last attempt: whatever it gives, or raises, goes on
    finally:
        if client is None:
            http.close()


def download(url: str, client: httpx.Client | None = None, sleep=time.sleep) -> bytes:
    response = _request("GET", url, client, sleep)
    response.raise_for_status()
    return response.content


def url_exists(url: str, client: httpx.Client | None = None, sleep=time.sleep) -> bool:
    """Whether the address answers 200 (True) or 404 (False). Any other answer is an error: a
    server that is down must not look like a file that has not been published."""
    response = _request("HEAD", url, client, sleep)
    if response.status_code == 404:
        return False
    response.raise_for_status()
    return True

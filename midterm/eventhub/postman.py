import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = os.getenv("EVENTHUB_BASE_URL", "http://127.0.0.1:8000/api/v1")
EMAIL = os.getenv("EVENTHUB_EMAIL", "organizer@eventhub.io")
PASSWORD = os.getenv("EVENTHUB_PASSWORD", "OrganizerPass123")


def basic_auth_header(email: str, password: str) -> str:
    token = base64.b64encode(f"{email}:{password}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


def print_response_body(body):
    if body is None:
        print("       Response: <empty>")
    elif isinstance(body, (dict, list)):
        print("       Response JSON:")
        print(json.dumps(body, indent=2))
    else:
        print(f"       Response: {body}")


def request_json(
    method: str,
    path: str,
    payload: dict | None = None,
    query: dict | None = None,
    auth: bool = False,
):
    url = f"{BASE_URL}{path}"
    if query:
        url = f"{url}?{urllib.parse.urlencode(query)}"

    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    if auth:
        headers["Authorization"] = basic_auth_header(EMAIL, PASSWORD)

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8")
            parsed = json.loads(body) if body else None
            return resp.status, parsed
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            parsed = json.loads(body) if body else None
        except json.JSONDecodeError:
            parsed = body
        return exc.code, parsed


def assert_status(label: str, actual: int, expected: int | tuple[int, ...], body):
    expected_tuple = expected if isinstance(expected, tuple) else (expected,)
    if actual not in expected_tuple:
        print(f"[FAIL] {label}: expected {expected_tuple}, got {actual}")
        print_response_body(body)
        sys.exit(1)
    print(f"[PASS] {label}: HTTP {actual}")
    print_response_body(body)


def main():
    # 1. Public list & filter checks
    status, categories = request_json("GET", "/categories/")
    assert_status("GET /categories/", status, 200, categories)

    status, events = request_json("GET", "/events/")
    assert_status("GET /events/", status, 200, events)

    for params in [
        {"category__slug": "web-dev"},
        {"affordable_or_web_dev": "true"},
        {"over_capacity": "true"},
        {"active_only": "true", "search": "React"},
    ]:
        status, filtered = request_json("GET", "/events/", query=params)
        assert_status(f"GET /events/ {params}", status, 200, filtered)

    # 2. Unauthenticated write should be rejected (401 or 403)
    status, unauth_body = request_json(
        "POST",
        "/events/",
        payload={
            "title": "Unauthorized Event",
            "slug": "unauthorized-event",
            "category_id": 1,
            "start_time": "2027-08-01T09:00:00Z",
            "end_time": "2027-08-01T11:00:00Z",
        },
        auth=False,
    )
    assert_status("Unauthenticated POST /events/", status, (401, 403), unauth_body)

    # 3. Ensure a category exists for creation tests
    if isinstance(categories, list) and categories:
        category_id = categories[0]["id"]
    else:
        status, created_cat = request_json(
            "POST",
            "/categories/",
            payload={"name": "API Testing", "slug": "api-testing"},
            auth=True,
        )
        assert_status("POST /categories/", status, 201, created_cat)
        category_id = created_cat["id"]

    # 4. Validation check: end_time before start_time -> 400
    status, bad_err = request_json(
        "POST",
        "/events/",
        payload={
            "title": "Invalid Range Event",
            "slug": "invalid-range-event",
            "category_id": category_id,
            "start_time": "2027-08-02T12:00:00Z",
            "end_time": "2027-08-02T10:00:00Z",
            "price": "25.00",
            "max_capacity": 50,
            "registered_count": 10,
        },
        auth=True,
    )
    assert_status("POST /events/ invalid dates", status, 400, bad_err)

    # 5. Create event -> 201
    status, created = request_json(
        "POST",
        "/events/",
        payload={
            "title": "Smoke Test Summit",
            "slug": "smoke-test-summit",
            "description": "Created by terminal test script.",
            "category_id": category_id,
            "start_time": "2027-09-10T09:00:00Z",
            "end_time": "2027-09-10T17:00:00Z",
            "price": "40.00",
            "max_capacity": 80,
            "registered_count": 12,
            "is_active": True,
        },
        auth=True,
    )
    assert_status("POST /events/ valid", status, 201, created)
    event_id = created["id"]

    # 6. Retrieve existing (200) and missing (404)
    status, detail_body = request_json("GET", f"/events/{event_id}/")
    assert_status(f"GET /events/{event_id}/", status, 200, detail_body)

    status, missing_body = request_json("GET", "/events/999999/")
    assert_status("GET /events/999999/ missing", status, 404, missing_body)

    # 7. Partial update -> 200
    status, updated = request_json(
        "PATCH",
        f"/events/{event_id}/",
        payload={"price": "19.99", "registered_count": 95},
        auth=True,
    )
    assert_status(f"PATCH /events/{event_id}/", status, 200, updated)
    assert updated["price"] == "19.99", f"Unexpected price: {updated}"

    # 8. Delete -> 204, then verify 404
    status, delete_body = request_json("DELETE", f"/events/{event_id}/", auth=True)
    assert_status(f"DELETE /events/{event_id}/", status, 204, delete_body)

    status, after_delete_body = request_json("GET", f"/events/{event_id}/")
    assert_status(f"GET /events/{event_id}/ after delete", status, 404, after_delete_body)

    print("\nAll EventHub API checks passed.")


if __name__ == "__main__":
    main()
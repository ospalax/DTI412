#!/usr/bin/env python3

from __future__ import annotations

import argparse
import ast
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:8000"

ANSI_RESET = "\033[0m"
ANSI_GREEN = "\033[32m"
ANSI_RED = "\033[31m"
ANSI_DIM = "\033[2m"


def _extract_constants(tree: ast.AST) -> dict[str, str]:
    constants: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        constants[target.id] = node.value.value
    return constants


def _str_from_expr(expr: ast.AST | None, constants: dict[str, str]) -> str | None:
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value
    if isinstance(expr, ast.Name):
        return constants.get(expr.id)
    return None


def _dict_values(node: ast.Dict, constants: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in zip(node.keys, node.values):
        key = _str_from_expr(k, constants)
        val = _str_from_expr(v, constants)
        if key is not None and val is not None:
            out[key] = val
    return out


def load_seed_creds(seed_path: Path) -> dict[str, tuple[str, str]]:
    """Extract {username: (username, password)} from seed_db.py without running Django."""
    creds: dict[str, tuple[str, str]] = {}
    if not seed_path.exists():
        return creds

    source = seed_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    constants = _extract_constants(tree)

    var_to_user: dict[str, str] = {}
    user_passwords: dict[str, str] = {}
    role_passwords: dict[str, str] = {}
    fallback_passwords: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            data = _dict_values(node, constants)
            username = data.get("username")
            if username and "password" in data:
                user_passwords[username] = data["password"]

        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            call = node.value
            if isinstance(call.func, ast.Attribute) and call.func.attr == "get_or_create":
                username = None
                for kw in call.keywords:
                    if kw.arg == "username":
                        username = _str_from_expr(kw.value, constants)
                    elif kw.arg == "defaults" and isinstance(kw.value, ast.Dict):
                        defaults = _dict_values(kw.value, constants)
                        username = username or defaults.get("username")
                        if username and "password" in defaults:
                            user_passwords[username] = defaults["password"]
                if username:
                    for target in node.targets:
                        if isinstance(target, ast.Tuple) and target.elts:
                            first = target.elts[0]
                            if isinstance(first, ast.Name):
                                var_to_user[first.id] = username
                        elif isinstance(target, ast.Name):
                            var_to_user[target.id] = username

        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "set_password" and node.args:
                pw = _str_from_expr(node.args[0], constants)
                if pw is not None:
                    fallback_passwords.append(pw)
                    if isinstance(node.func.value, ast.Name):
                        var_name = node.func.value.id
                        if var_name in var_to_user:
                            user_passwords[var_to_user[var_name]] = pw
                        elif "lecturer" in var_name.lower():
                            role_passwords["lecturer"] = pw
                        elif "student" in var_name.lower():
                            role_passwords["student"] = pw

    usernames: list[str] = list(var_to_user.values())
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            data = _dict_values(node, constants)
            if "username" in data and data["username"] not in usernames:
                usernames.append(data["username"])

    default_pw = fallback_passwords[-1] if fallback_passwords else None
    for username in usernames:
        if username in user_passwords:
            creds[username] = (username, user_passwords[username])
        elif "lecturer" in username.lower() and "lecturer" in role_passwords:
            creds[username] = (username, role_passwords["lecturer"])
        elif "student" in username.lower() and "student" in role_passwords:
            creds[username] = (username, role_passwords["student"])
        elif default_pw is not None:
            creds[username] = (username, default_pw)

    return creds


def call_api(
    base_url: str,
    method: str,
    path: str,
    auth: tuple[str, str] | None = None,
    payload: dict | None = None,
):
    url = f"{base_url.rstrip('/')}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode("ascii")
        headers["Authorization"] = f"Basic {token}"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, _json_or_text(body)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return exc.code, _json_or_text(body)
    except urllib.error.URLError as exc:
        return 0, str(exc.reason)


def _json_or_text(raw: str):
    try:
        return json.loads(raw)
    except Exception:
        return raw


def _format_json(body, max_chars: int, full_json: bool) -> str:
    if isinstance(body, (dict, list)):
        text = json.dumps(body, indent=2, ensure_ascii=False)
    else:
        text = str(body).strip()
        if "<html" in text.lower():
            return "<html response>"
    if not full_json and len(text) > max_chars:
        return text[:max_chars].rstrip() + "\n  ... (truncated; use --full-json)"
    return text


def check(
    base_url: str,
    name: str,
    method: str,
    path: str,
    expected: tuple[int, ...],
    auth=None,
    payload=None,
    body_check=None,
    show_json: bool = True,
    full_json: bool = False,
    max_chars: int = 360,
):
    code, body = call_api(base_url, method, path, auth=auth, payload=payload)
    code_ok = code in expected
    body_ok = True
    body_reason = ""
    if code_ok and body_check is not None:
        try:
            res = body_check(body)
            if isinstance(res, tuple):
                body_ok, body_reason = res
            else:
                body_ok = bool(res)
        except Exception as exc:
            body_ok = False
            body_reason = f"assertion error: {exc}"

    ok = code_ok and body_ok
    color = ANSI_GREEN if ok else ANSI_RED
    mark = f"{color}{'PASS' if ok else 'FAIL'}{ANSI_RESET}"
    detail = "" if ok else (f" ({body_reason})" if body_reason else "")
    print(f"{mark}  {method:<6} {path:<36} got={code} exp={expected}  [{name}]{detail}")

    if show_json or not ok:
        rendered = _format_json(body, max_chars=max_chars, full_json=full_json)
        indented = "\n".join(f"  {line}" for line in rendered.splitlines())
        print(f"{ANSI_DIM}{indented}{ANSI_RESET}")

    return ok, code, body


def _unwrap_list(body):
    if isinstance(body, dict) and isinstance(body.get("results"), list):
        return body["results"]
    return body if isinstance(body, list) else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Lab 07 API & browser verification.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--auth", default=None, help="Override credentials as user:password")
    parser.add_argument(
        "--seed-file",
        default="accounts/management/commands/seed_db.py",
        help="Path to seed command file",
    )
    parser.add_argument("--keep", action="store_true", help="Keep created test requests")
    parser.add_argument("--browser", action="store_true", help="Also check accounts HTML routes")
    parser.add_argument(
        "--challenges",
        action="store_true",
        help="Also test optional Section 5 challenge features (search/filter/nested)",
    )
    parser.add_argument("--no-json", action="store_true", help="Suppress JSON bodies on PASS")
    parser.add_argument("--full-json", action="store_true", help="Print full JSON without truncation")
    parser.add_argument("--max-chars", type=int, default=360, help="Max JSON chars per check")
    args = parser.parse_args()

    base_url = args.base_url
    show_json = not args.no_json
    seed_creds = load_seed_creds(Path(args.seed_file))

    if args.auth:
        user, pw = args.auth.split(":", 1)
        student_auth = (user, pw)
        lecturer_auth = (user, pw)
    else:
        student_auth = seed_creds.get("student1") or next(
            (v for k, v in seed_creds.items() if "lecturer" not in k.lower()),
            None,
        )
        lecturer_auth = seed_creds.get("dr_novak") or next(
            (v for k, v in seed_creds.items() if "lecturer" in k.lower()),
            student_auth,
        )

    if student_auth is None:
        print(f"WARN  No credentials found in {args.seed_file}; pass --auth user:pass for write tests.")

    checks: list[bool] = []

    def run_check(name, method, path, expected, auth=None, payload=None, body_check=None):
        ok, code, body = check(
            base_url,
            name,
            method,
            path,
            expected,
            auth=auth,
            payload=payload,
            body_check=body_check,
            show_json=show_json,
            full_json=args.full_json,
            max_chars=args.max_chars,
        )
        checks.append(ok)
        return ok, code, body

    # 1. Router root & read endpoints
    run_check(
        "router root",
        "GET",
        "/api/v1/",
        (200,),
        body_check=lambda b: (
            isinstance(b, dict) and "students" in b and "requests" in b,
            "missing students/requests keys",
        ),
    )
    run_check(
        "students list",
        "GET",
        "/api/v1/students/",
        (200,),
        body_check=lambda b: (_unwrap_list(b) is not None, "expected list or paginated results"),
    )
    run_check(
        "requests list",
        "GET",
        "/api/v1/requests/",
        (200,),
        auth=student_auth,
        body_check=lambda b: (_unwrap_list(b) is not None, "expected list or paginated results"),
    )
    run_check(
        "filter status",
        "GET",
        "/api/v1/requests/?status=Approved",
        (200,),
        auth=student_auth,
        body_check=lambda b: (
            (items := _unwrap_list(b)) is not None
            and all(str(r.get("status", "")).lower() == "approved" for r in items),
            "non-approved row in filtered response",
        ),
    )

    # 2. Unauthenticated write guard
    run_check(
        "anon post blocked",
        "POST",
        "/api/v1/requests/",
        (401, 403),
        auth=None,
        payload={
            "company_name": "AnonCorp",
            "position": "Intern",
            "start_date": "2027-06-01",
            "end_date": "2027-08-31",
        },
    )

    # 3. Validation checks (dates + GPA)
    bad_expected = (400,) if student_auth else (400, 401, 403)
    create_expected = (201,) if student_auth else (201, 401, 403)

    run_check(
        "bad dates",
        "POST",
        "/api/v1/requests/",
        bad_expected,
        auth=student_auth,
        payload={
            "company_name": "BadDates",
            "position": "Intern",
            "start_date": "2027-08-10",
            "end_date": "2027-06-01",
        },
        body_check=lambda b: True if not student_auth else ("end_date" in b, "missing end_date error"),
    )

    if student_auth:
        run_check(
            "bad gpa",
            "POST",
            "/api/v1/students/",
            (400,),
            auth=lecturer_auth,
            payload={
                "user": 1,
                "student_id": "STU999",
                "gpa": "1.50",
                "major": "CS",
            },
            body_check=lambda b: ("gpa" in b, "missing gpa error"),
        )

    # 4. CRUD + PUT/PATCH + approve/reject lifecycle
    ok, code, created = run_check(
        "create",
        "POST",
        "/api/v1/requests/",
        create_expected,
        auth=student_auth,
        payload={
            "company_name": "SmokeTestCorp",
            "position": "Intern",
            "start_date": "2027-06-01",
            "end_date": "2027-08-31",
        },
        body_check=lambda b: True if not student_auth else (
            isinstance(b, dict) and b.get("company_name") == "SmokeTestCorp" and "id" in b,
            "unexpected create payload",
        ),
    )

    if code == 201 and isinstance(created, dict) and "id" in created:
        req_id = created["id"]
        run_check(
            "detail",
            "GET",
            f"/api/v1/requests/{req_id}/",
            (200,),
            auth=student_auth,
            body_check=lambda b: (
                isinstance(b, dict) and "student_detail" in b,
                "missing student_detail",
            ),
        )
        run_check(
            "patch",
            "PATCH",
            f"/api/v1/requests/{req_id}/",
            (200,),
            auth=student_auth,
            payload={"position": "QA Intern"},
            body_check=lambda b: (b.get("position") == "QA Intern", "position not updated"),
        )
        run_check(
            "put",
            "PUT",
            f"/api/v1/requests/{req_id}/",
            (200,),
            auth=student_auth,
            payload={
                "company_name": "SmokeTestCorp",
                "position": "Fullstack Intern",
                "start_date": "2027-06-05",
                "end_date": "2027-08-25",
            },
            body_check=lambda b: (
                b.get("position") == "Fullstack Intern" and b.get("start_date") == "2027-06-05",
                "PUT did not apply full payload",
            ),
        )
        run_check(
            "approve",
            "POST",
            f"/api/v1/requests/{req_id}/approve/",
            (200,),
            auth=lecturer_auth,
            body_check=lambda b: (
                isinstance(b, dict)
                and str((b.get("data") or b).get("status", "")).lower() == "approved",
                "status not approved",
            ),
        )
        if not args.keep:
            run_check("delete", "DELETE", f"/api/v1/requests/{req_id}/", (204,), auth=student_auth)

        # Separate record to verify /reject/ transition without mutating the approved record
        ok_r, code_r, rej_created = run_check(
            "create for reject",
            "POST",
            "/api/v1/requests/",
            (201,),
            auth=student_auth,
            payload={
                "company_name": "RejectTestCorp",
                "position": "Intern",
                "start_date": "2027-06-01",
                "end_date": "2027-08-31",
            },
        )
        if code_r == 201 and isinstance(rej_created, dict) and "id" in rej_created:
            rej_id = rej_created["id"]
            run_check(
                "reject",
                "POST",
                f"/api/v1/requests/{rej_id}/reject/",
                (200,),
                auth=lecturer_auth,
                body_check=lambda b: (
                    isinstance(b, dict)
                    and str((b.get("data") or b).get("status", "")).lower() == "rejected",
                    "status not rejected",
                ),
            )
            if not args.keep:
                run_check("delete rejected", "DELETE", f"/api/v1/requests/{rej_id}/", (204,), auth=student_auth)

    # 5. Optional Section 5 challenge checks (SearchFilter / DjangoFilterBackend)
    if args.challenges:
        run_check(
            "search TechCorp",
            "GET",
            "/api/v1/requests/?search=TechCorp",
            (200,),
            body_check=lambda b: (
                (items := _unwrap_list(b)) is not None and len(items) >= 1,
                "expected at least one TechCorp result (requires SearchFilter)",
            ),
        )

    # 6. Optional browser routes
    if args.browser:
        for route in ("/login/", "/register/", "/dashboard/", "/lecturer/", "/profile/", "/submit-request/"):
            run_check("html", "GET", route, (200, 302), auth=student_auth)

    passed = sum(checks)
    print(f"\n{passed}/{len(checks)} passed")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())

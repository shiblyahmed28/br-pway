"""BR rows for the core authorization matrix (CR-107). Merged into EXPECTED and REQUIRES by the core tests.

Each BR prompt that adds an endpoint adds its rows here. BR's own permission and scope tests live in each `br_*` app.
"""

# route -> status for a signed-in user with NO permissions (200 = authentication only)
EXPECTED: dict[str, int] = {
    "api/v1/br/config/": 200,
    "api/v1/br/me/scope/": 403,
    "api/v1/br/offices/tree/": 403,
    "api/v1/br/offices/": 403,
    "api/v1/br/offices/<path:key>/": 403,
    "api/v1/br/offices/<path:key>/roles/": 403,
    "api/v1/br/offices/<path:key>/roles/<str:role_code>/": 403,
}

# (route, method) -> "auth" (signed in) | "member" | "super" | a permission code
REQUIRES: dict[tuple[str, str], str | tuple[str, ...]] = {
    ("api/v1/br/config/", "get"): "auth",
    ("api/v1/br/me/scope/", "get"): "member",
    ("api/v1/br/offices/tree/", "get"): "br.org.view",
    ("api/v1/br/offices/", "post"): "br.org.manage",
    ("api/v1/br/offices/<path:key>/", "get"): "br.org.view",
    ("api/v1/br/offices/<path:key>/", "patch"): "br.org.manage",
    ("api/v1/br/offices/<path:key>/roles/", "get"): "br.roles.manage",
    ("api/v1/br/offices/<path:key>/roles/", "post"): "br.roles.manage",
    ("api/v1/br/offices/<path:key>/roles/<str:role_code>/", "get"): "br.roles.manage",
    ("api/v1/br/offices/<path:key>/roles/<str:role_code>/", "patch"): "br.roles.manage",
}

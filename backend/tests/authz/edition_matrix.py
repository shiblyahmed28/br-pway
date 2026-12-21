"""BR rows for the core authorization matrix (CR-107). Merged into EXPECTED and REQUIRES by the core tests.

Each BR prompt that adds an endpoint adds its rows here. BR's own permission and scope tests live in each `br_*` app.
"""

# route -> status for a signed-in user with NO permissions (200 = authentication only)
EXPECTED: dict[str, int] = {
    "api/v1/br/config/": 200,
}

# (route, method) -> "auth" (signed in) | "member" | "super" | a permission code
REQUIRES: dict[tuple[str, str], str | tuple[str, ...]] = {
    ("api/v1/br/config/", "get"): "auth",
}

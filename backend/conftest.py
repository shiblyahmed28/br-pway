"""Project-wide pytest plugins: fake JWKS, token and authenticated-client fixtures for every test."""

pytest_plugins = ["core.accounts.tests.fixtures", "core.organizations.tests.fixtures"]

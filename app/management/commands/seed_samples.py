"""A local sample workspace that runs real standards end to end.

Creates a demo user and the "Acme Samples" workspace, installs marketplace
standards, and adds three artifact projects whose files are built here (no
Git platform, no network): one that holds most standards, two that break
some. A "SOC 2" report covers the standards labelled soc2 on every project.
Each project's files are uploaded as a commit, which queues its
standards exactly as a push would, so the procrastinate worker runs them in
the local sandbox and real results (and their evidence) land in the app.

    uv run python manage.py seed_samples           # create (or recreate) the workspace
    uv run python manage.py seed_samples --clear   # remove it
"""
from __future__ import annotations

import io
import zipfile

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from app.application import artifact_service, marketplace_service
from app.application.compliance import ReportService
from app.domain.models import Membership, StandardLabel, Tenant, User

WORKSPACE = "Acme Samples"
SLUG = "acme-samples"
EMAIL = "demo@gitgrit.local"
PASSWORD = "samples-demo-2026"

STANDARDS = (
    "readme-exists",
    "license-file",
    "codeowners-file",
    "ci-config-required",
    "gitignore-exists",
    "dockerfile-exists",
    "no-latest-tag-in-dockerfile",
    "no-secrets-in-code",
    "dependency-lockfile-exists",
    "python-version-specified",
)

CI = """name: ci
on: [push]
jobs:
  test:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - run: make test
"""

PROJECTS = {
    "payments-api": {
        "description": "Python payment service: holds nearly every standard.",
        "stack": "Payments",
        "files": {
            "README.md": "# payments-api\n\nCharges cards and settles payouts.\n\n## Run\n\n    uv run app\n",
            "LICENSE": "MIT License\n\nCopyright (c) 2026 Acme\n\nPermission is hereby granted, free of charge...\n",
            "CODEOWNERS": "* @acme/payments\n",
            ".gitignore": "__pycache__/\n.venv/\n*.pyc\n",
            ".python-version": "3.13\n",
            "pyproject.toml": '[project]\nname = "payments-api"\nversion = "1.4.0"\nrequires-python = ">=3.13"\n',
            "uv.lock": "version = 1\nrequires-python = \">=3.13\"\n",
            "Dockerfile": "FROM python:3.13-slim\nWORKDIR /app\nCOPY . .\nRUN pip install .\nCMD [\"payments-api\"]\n",
            ".github/workflows/ci.yml": CI,
            "src/payments/__init__.py": "",
            "src/payments/charge.py": "def charge(card, amount):\n    return {\"card\": card[-4:], \"amount\": amount}\n",
        },
    },
    "web-storefront": {
        "description": "Node storefront: unpinned base image, committed private key, no license.",
        "stack": "Storefront",
        "files": {
            "README.md": "# web-storefront\n\nThe shop front end.\n",
            "package.json": '{\n  "name": "web-storefront",\n  "scripts": {"build": "vite build", "test": "vitest"}\n}\n',
            "package-lock.json": '{\n  "name": "web-storefront",\n  "lockfileVersion": 3\n}\n',
            "Dockerfile": "FROM node:latest AS build\nWORKDIR /app\nCOPY . .\nRUN npm ci && npm run build\n\nFROM nginx:1.27-alpine\nCOPY --from=build /app/dist /usr/share/nginx/html\n",
            ".gitignore": "node_modules/\ndist/\n",
            "certs/server.key": "-----BEGIN PRIVATE KEY-----\n(sample, not a real key)\n-----END PRIVATE KEY-----\n",
            ".github/workflows/ci.yml": CI,
            "src/main.ts": "console.log('storefront');\n",
        },
    },
    "auth-service": {
        "description": "Python auth service: no CI, no CODEOWNERS, untagged base image, a committed .env.",
        "stack": "Identity",
        "files": {
            "README.md": "# auth-service\n\nIssues and verifies session tokens.\n",
            "LICENSE": "Apache License\nVersion 2.0, January 2004\n",
            "pyproject.toml": '[project]\nname = "auth-service"\nversion = "0.9.0"\n',
            "Dockerfile": "FROM ubuntu\nRUN apt-get update && apt-get install -y python3\nCOPY . /srv\nCMD [\"python3\", \"/srv/app.py\"]\n",
            "config/.env": "DATABASE_URL=postgres://auth:sample@db/auth\n",
            "app.py": "def verify(token):\n    return token.startswith('sess_')\n",
        },
    },
}


def _zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in sorted(files.items()):
            archive.writestr(path, content)
    return buffer.getvalue()


class Command(BaseCommand):
    help = "Create a local sample workspace whose standards run for real in the sandbox"

    def add_arguments(self, parser):
        parser.add_argument("--clear", action="store_true", help="Remove the sample workspace")

    def handle(self, *args, clear=False, **options):
        Tenant.objects.filter(slug=SLUG).delete()
        if clear:
            self.stdout.write("Removed the sample workspace.")
            return
        call_command("seed_marketplace", verbosity=0)

        with transaction.atomic():
            user = self._user()
            tenant = Tenant.objects.create(name=WORKSPACE, slug=SLUG)
            Membership.objects.create(user=user, tenant=tenant, role=Membership.Role.OWNER)
            standard_ids = [
                marketplace_service.install_standard(tenant, user, slug)[0].pk for slug in STANDARDS
            ]
            projects = [
                (
                    artifact_service.create_artifact_project(
                        tenant,
                        name=name,
                        external_id=f"sample-{name}",
                        stack=spec["stack"],
                        description=spec["description"],
                        standard_ids=standard_ids,
                    ).project,
                    spec,
                )
                for name, spec in PROJECTS.items()
            ]
            soc2 = StandardLabel.objects.create(tenant=tenant, name="soc2")
            soc2.standards.set(standard_ids[:6])
            ReportService.save(
                tenant,
                {
                    "name": "SOC 2",
                    "description": "What our auditor asks for from the code.",
                    "labels": [soc2], "standards": [], "all_projects": True, "stacks": [], "projects": [],
                },
                by=user,
            )
        for project, spec in projects:
            artifact_service.upload_commit(
                project, _zip(spec["files"]), message="Sample build", author="seed_samples", user=user
            )
            self.stdout.write(f"  {project.name}: uploaded, standards queued")
        self.stdout.write(
            self.style.SUCCESS(f"Sign in as {EMAIL} / {PASSWORD}; the worker runs the queued standards.")
        )

    def _user(self) -> User:
        from allauth.account.models import EmailAddress

        user = User.objects.filter(email=EMAIL).first() or User(username="demo", email=EMAIL)
        user.is_superuser = user.is_staff = True
        if not user.check_password(PASSWORD):  # re-hashing would sign the demo user out
            user.set_password(PASSWORD)
        user.save()
        EmailAddress.objects.update_or_create(
            user=user, email=EMAIL, defaults={"verified": True, "primary": True}
        )
        return user

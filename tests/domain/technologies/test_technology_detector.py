from django.test import SimpleTestCase

from app.domain.evidence import SourceUnreadable
from app.domain.technologies import DetectedTechnologies, TechnologyDetector

DEPLOYMENT = "apiVersion: apps/v1\nkind: Deployment\n"


class Files:
    def __init__(self, files, unreadable=()):
        self._files, self._unreadable, self.opened = files, unreadable, []

    def files(self):
        return list(self._files)

    def read(self, path):
        self.opened.append(path)
        if path in self._unreadable:
            raise SourceUnreadable(path)
        return self._files.get(path)


class TechnologyDetectorTests(SimpleTestCase):
    def found(self, files, repository=None):
        return TechnologyDetector(Files(files), Files(repository or files)).detect().found

    def test_each_technology_and_the_file_that_shows_it(self):
        for name, path, text in (
            ("Django", "manage.py", ""),
            ("Django", "requirements.txt", "Django>=5\n"),
            ("Django", "pyproject.toml", 'dependencies = ["django>=5"]\n'),
            ("Docker", "api/Dockerfile", ""),
            ("Docker Compose", "docker-compose.prod.yml", ""),
            ("GitHub Actions", ".github/workflows/ci.yml", ""),
            ("GitLab CI", ".gitlab-ci.yml", ""),
            ("Kubernetes", "deploy/web.yaml", DEPLOYMENT),
            ("Kubernetes", "chart/Chart.yaml", ""),
            ("OpenAPI", "openapi.yaml", "openapi: 3.1.0\n"),
            ("OpenAPI", "docs/swagger.json", '{"swagger": "2.0"}'),
            ("Terraform", "infra/main.tf", ""),
        ):
            with self.subTest(path=path):
                self.assertEqual(self.found({path: text}), {name: path})

    def test_look_alikes(self):
        for path, text in (
            ("requirements.txt", "django-environ\ndjangorestframework-stubs\n"),
            ("config/app.yaml", "name: app\n"),
            ("Dockerfile.md", ""),
            (".dockerignore", ""),
            ("openapi.yaml", "title: notes\n"),
            ("node_modules/x/Dockerfile", ""),
            ("tests/fixtures/deploy.yaml", DEPLOYMENT),
        ):
            with self.subTest(path=path):
                self.assertEqual(self.found({path: text}), {})

    def test_a_monorepo_project_has_the_repositorys_ci_and_its_own_files(self):
        found = self.found({"main.go": ""}, {".github/workflows/ci.yml": "", "web/Dockerfile": "", "api/main.go": ""})
        self.assertEqual(found, {"GitHub Actions": ".github/workflows/ci.yml"})

    def test_a_file_that_cannot_be_read_shows_nothing(self):
        files = Files({"k8s/a.yaml": DEPLOYMENT, "k8s/b.yaml": DEPLOYMENT}, unreadable=["k8s/a.yaml"])
        self.assertEqual(TechnologyDetector(files, files).detect().found, {"Kubernetes": "k8s/b.yaml"})

    def test_looks_again_only_when_the_manifests_changed(self):
        files = Files({f"config/{n}.yaml": "a: 1\n" for n in range(9)})
        first = TechnologyDetector(files, files).detect()
        files.opened.clear()
        self.assertEqual(TechnologyDetector(files, files, first).detect(), first)
        self.assertEqual(files.opened, [])

        more = Files({**files._files, "config/web.yaml": DEPLOYMENT})
        self.assertEqual(TechnologyDetector(more, more, first).detect().found, {"Kubernetes": "config/web.yaml"})

    def test_opens_last_times_manifest_first(self):
        files = Files({"k8s/a.yaml": "a: 1\n", "k8s/z.yaml": DEPLOYMENT})
        first = TechnologyDetector(files, files).detect()
        files.opened.clear()
        TechnologyDetector(files, files, first).detect()
        self.assertEqual(files.opened, ["k8s/z.yaml"])

    def test_opens_a_limited_number_of_files(self):
        files = Files({f"config/{n}.yaml": "a: 1\n" for n in range(500)})
        TechnologyDetector(files, files).detect()
        self.assertEqual(len(files.opened), TechnologyDetector.MAX_MANIFESTS)

    def test_stored_and_read_back_the_same(self):
        detected = DetectedTechnologies({"Docker": "Dockerfile"}, "abc")
        self.assertEqual(DetectedTechnologies.from_dict(detected.to_dict()), detected)
        self.assertIsNone(DetectedTechnologies.from_dict(None))

# needs: common, source, node, python_project
import re

DEPENDENCY_FILES = ("package.json", "pyproject.toml", "requirements*.txt", "pipfile", "setup.py", "go.mod", "cargo.toml", "gemfile",
                    "composer.json", "pom.xml", "build.gradle*", "*.csproj", "mix.exs", "package.swift")
# What a repository holds when its code runs somewhere, and isn't only installed by others.
RUNS = ("dockerfile*", "*.dockerfile", "containerfile", "procfile", "docker-compose*.y*ml", "compose*.y*ml", "chart.yaml", "kustomization.y*ml",
        "skaffold.yaml", "serverless.y*ml", "samconfig.toml", "fly.toml", "render.yaml", "app.yaml", "heroku.yml", "vercel.json",
        "netlify.toml", "wrangler.toml", "wrangler.json*", "manage.py", "cdk.json", "deploy.y*ml", "deployment.y*ml")


WEB_SERVERS = {"express", "fastify", "koa", "@nestjs/core", "@hapi/hapi", "hono", "next", "nuxt", "django", "flask", "fastapi", "starlette",
               "aiohttp", "sanic", "litestar", "tornado"}
# The same in other languages; a framework's own go.mod names it on its module line.
SERVES = re.compile(r"^(?!module ).*(gin-gonic/gin|go-chi/chi|labstack/echo|gofiber/fiber|gorilla/mux|spring-boot-starter-web|Microsoft\.NET\.Sdk\.Web|"
                    r"[\"']rails[\"']|[\"']sinatra[\"']|laravel/framework)", re.M)


def runs_somewhere(project):
    """Is this an application, and not a library? It is packed to run, or a
    web framework is among what it installs for real (not only for tests)."""
    files = own_files(project.list_files())
    if find(files, *RUNS) or every_dependency(packages(project), "dependencies") & WEB_SERVERS:
        return True
    named = {_named(r)[0] for _, doc in pyprojects(project) for r in (doc.get("project") or {}).get("dependencies") or []}
    texts = read_all(project.get_file_content, find(files, "requirements.txt"), limit=10).values()
    named |= {_named(line)[0] for text in texts for line in text.split("\n") if line.strip()}
    others = read_all(project.get_file_content, find(files, "go.mod", "pom.xml", "build.gradle*", "gemfile", "*.csproj", "composer.json"), limit=10)
    return bool(named & WEB_SERVERS) or any(SERVES.search(text) for text in others.values())


def has_dependencies(project):
    return bool(find(own_files(project.list_repository_files()), *DEPENDENCY_FILES))


def has_infrastructure(project):
    """Terraform, Kubernetes, CloudFormation, Bicep, Pulumi or Ansible code."""
    files = own_files(project.list_repository_files())
    return bool(find(files, "*.tf", "*.tofu", "*.bicep", "chart.yaml", "kustomization.y*ml", "pulumi.yaml", "cdk.json", "*cloudformation*", "ansible.cfg",
                     "playbook*.y*ml", "*/k8s*/*.y*ml", "*/kubernetes*/*.y*ml", "*/manifests/*.y*ml", "*deployment.y*ml", "statefulset.y*ml"))

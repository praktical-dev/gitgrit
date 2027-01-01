"""Web and the core worker never load the LLM client (litellm).

Loading it costs about 140 MB per process: on the 2 GB host, web's two
gunicorn workers and the core worker carried it without ever calling a
model, and a burst of standard runs froze the machine. Only the
background worker, which guesses the dependency map and finds a
provider's models, loads it (at startup, on purpose).

Each check runs in a fresh interpreter, so what other tests imported
cannot hide or fake a leak. It imports what the process loads at startup,
then every module a request handler or a core task imports inside its
body, and asserts ``litellm`` is still not loaded. The core worker loads
the URL conf too: a notification's link is ``reverse()``d there, which is
how it came to carry litellm (through a stack view).
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap

from django.conf import settings
from django.test import SimpleTestCase

PRELUDE = textwrap.dedent('''
    import ast, importlib, inspect, sys
    import django
    django.setup()

    def body_imports(source, package=""):
        names = []
        for node in ast.walk(ast.parse(textwrap.dedent(source))):
            if isinstance(node, ast.Import):
                names += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                names.append(node.module)
        return names

    import textwrap

    def load(names):
        for name in names:
            importlib.import_module(name)

    def leak():
        return "litellm" in sys.modules
''')

WEB = PRELUDE + textwrap.dedent('''
    load(["gitgrit.urls", "gitgrit.wsgi", "gitgrit.asgi"])
    from django.urls import get_resolver
    get_resolver().url_patterns
    # What views import inside their bodies, when a request comes.
    for name, module in list(sys.modules.items()):
        if name.startswith("app.presentation") and getattr(module, "__file__", None):
            load(body_imports(open(module.__file__).read()))
    print("LEAK" if leak() else "CLEAN")
''')

CORE = PRELUDE + textwrap.dedent('''
    from procrastinate.contrib.django import app as procrastinate_app
    load(["app.tasks"])
    core = [t for t in procrastinate_app.tasks.values() if t.queue in ("standards", "notifications")]
    assert core, "no core task registered"
    # What each core task imports when it runs, and what those import when they run.
    first = []
    for task in core:
        first += body_imports(inspect.getsource(task.func))
    load(first)
    for name in first:
        module = sys.modules[name]
        if name.startswith("app.") and getattr(module, "__file__", None):
            load(body_imports(open(module.__file__).read()))
    # A notification's link is reverse()d in the worker, which loads the
    # URL conf: every view module comes with it.
    from django.urls import get_resolver
    get_resolver().url_patterns
    print("LEAK" if leak() else "CLEAN")
''')


def run(script: str) -> str:
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": os.environ.get("DJANGO_SETTINGS_MODULE", "gitgrit.settings_test")}
    done = subprocess.run([sys.executable, "-c", script], cwd=settings.BASE_DIR, env=env,
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-3000:]
    return done.stdout.strip().splitlines()[-1]


class LLMImportFootprintTests(SimpleTestCase):
    def test_the_web_app_never_loads_litellm(self):
        self.assertEqual(run(WEB), "CLEAN")

    def test_the_core_worker_never_loads_litellm(self):
        self.assertEqual(run(CORE), "CLEAN")

    def test_the_check_would_see_a_leak(self):
        self.assertEqual(run(PRELUDE + "import litellm\nprint('LEAK' if leak() else 'CLEAN')"), "LEAK")

# needs: common
import re

SOURCE = (".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte", ".go", ".java", ".kt", ".rb", ".php", ".cs", ".rs", ".scala")
NOT_SOURCE = ("/test/", "/tests/", "__tests__/", "/spec/", "testdata/", "fixtures/", "examples/", "example/", "docs/",
              "migrations/", "e2e/", "benchmark/", "benchmarks/", ".test.", ".spec.", "_test.", "/test_", "conftest.py", ".min.", ".d.ts", "generated", "_pb2", ".pb.", "_pb.", ".designer.cs", ".g.dart")
MOST = 200


def source_files(project, extensions=SOURCE, tests=False):
    """Our own source files, without tests and generated code."""
    looked_for(*(f"*{e}" for e in extensions))
    files = [p for p in own_files(project.list_files()) if p.lower().endswith(tuple(extensions))]
    return [p for p in files if any(n in "/" + p.lower() for n in NOT_SOURCE) == tests] if tests is not None else files


def scan(project, rules, passed, failed, extensions=SOURCE, extra=(), tests=False):
    """Looks for ``{pattern: what is wrong}`` line by line. Reads at most MOST
    files and says so when there are more, so a pass never claims too much."""
    paths = source_files(project, extensions, tests)
    paths += [p for p in find(own_files(project.list_files()), *extra) if p not in paths] if extra else []
    if not paths:
        return not_applicable("no source files of this kind")
    compiled = [(re.compile(p), why) for p, why in rules.items()]
    problems = []
    for path, text in read_all(project.get_file_content, paths, limit=MOST).items():
        for number, line in enumerate(text.split("\n"), 1):
            if len(line) > 1000 or re.match(r"\s*(#|//|\*|/\*)", line):
                continue
            problems += [f"{path}:{number}: {why}" for rule, why in compiled if rule.search(line)]
    read = min(len(paths), MOST)
    note = f" in the first {MOST} of {len(paths)} files" if len(paths) > MOST else f" in {read} files"
    result = verdict(problems, read, passed + note, failed, files_not_read=max(0, len(paths) - MOST))
    return result

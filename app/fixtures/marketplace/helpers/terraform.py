# needs: common
import re


class Block:
    """One HCL block: ``resource "aws_s3_bucket" "logs" { ... }``."""

    def __init__(self, kind, labels, body, path, line):
        self.kind, self.labels, self.body, self.path, self.line = kind, labels, body, path, line

    def __str__(self):
        return f"{self.path}:{self.line}: {'.'.join([self.kind, *self.labels]) if self.kind != 'resource' else '.'.join(self.labels)}"

    def get(self, name):
        """An argument set directly in this block, as written, or None."""
        found = re.search(rf"^\s*{re.escape(name)}\s*=\s*(.+?)\s*$", _top_level(self.body), re.M)
        return found.group(1).strip().strip('"') if found else None

    def has(self, name):
        """Is there an argument, or a nested block, with this name?"""
        return bool(re.search(rf"^\s*(dynamic\s+\"{re.escape(name)}\"|{re.escape(name)}\b)", self.body, re.M))

    def nested(self, name):
        return [b for b in _blocks(self.body, self.path, self.line) if b.kind == name]


def _top_level(body):
    """The body with everything inside nested braces removed."""
    out, depth = [], 0
    for char in body:
        depth += char == "{"
        if depth == 0 or char == "\n":
            out.append(char)
        depth -= char == "}"
    return "".join(out)


def _without_comments(text):
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"^(\s*)(#|//).*$", r"\1", text, flags=re.M)


def _blocks(text, path, first=1):
    out, at = [], 0
    opening = re.compile(r'^[ \t]*([A-Za-z_][\w-]*)((?:[ \t]+"[^"\n]*")*)[ \t]*\{', re.M)
    while found := opening.search(text, at):
        depth, end, quoted = 1, found.end(), False
        while end < len(text) and depth:
            char = text[end]
            if char == '"' and text[end - 1] != "\\":
                quoted = not quoted
            elif char == "\n":
                quoted = False
            elif not quoted:
                depth += (char == "{") - (char == "}")
            end += 1
        line = first + text.count("\n", 0, found.start(1))
        out.append(Block(found.group(1), re.findall(r'"([^"]*)"', found.group(2)), text[found.end():end - 1], path, line))
        at = end
    return out


def terraform(project):
    """Every top-level block of every .tf file."""
    paths = [p for p in find(own_files(project.list_files()), "*.tf", "*.tofu")]
    texts = read_all(project.get_file_content, paths, limit=150)
    return [b for path, text in texts.items() for b in _blocks(_without_comments(text), path)]


def resources(blocks, *types):
    return [b for b in blocks if b.kind == "resource" and b.labels and b.labels[0] in types]


def is_false(value):
    """Written out as off. A variable or an expression is not: it can't be
    told from the code."""
    return value is not None and value.lower() == "false"


def check_resources(project, types, problem, passed, failed, what):
    """Runs ``problem(block, every block)`` over the resources of these types."""
    blocks = terraform(project)
    found = resources(blocks, *types)
    if not found:
        return not_applicable(f"no {what} in Terraform")
    problems = [f"{b}: {wrong}" for b in found if (wrong := problem(b, blocks))]
    return verdict(problems, len(found), passed, failed)

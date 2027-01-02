# needs: common
import re


def dockerfiles(project):
    """{path: [(line, INSTRUCTION, arguments)]} for every Dockerfile, with
    continued lines joined and comments dropped."""
    paths = find(own_files(project.list_files()), "dockerfile", "dockerfile.*", "*.dockerfile", "containerfile")
    paths = [p for p in paths if not p.lower().endswith((".dockerignore", ".md", ".j2", ".tmpl"))]
    return {p: _instructions(t) for p, t in read_all(project.get_file_content, paths, limit=40).items()}


def _instructions(text):
    out, buffer, start, heredoc = [], "", 0, None
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if heredoc:
            if line == heredoc:
                heredoc = None
            elif out:
                out[-1] = (out[-1][0], out[-1][1], out[-1][2] + "\n" + line)
            continue
        if not line or line.startswith("#"):
            continue
        start = start if buffer else number
        buffer += line
        if line.endswith("\\"):
            buffer = buffer[:-1] + " "
            continue
        word, _, rest = buffer.partition(" ")
        out.append((start, word.upper(), rest.strip()))
        opened = re.search(r"<<-?\s*[\"']?(\w+)[\"']?", rest) if word.upper() in ("RUN", "COPY", "ADD") else None
        heredoc = opened.group(1) if opened else None
        buffer = ""
    return out


def stages(instructions):
    """[(image, alias, instructions)], one per FROM, in order."""
    out = []
    for item in instructions:
        if item[1] == "FROM":
            words = [w for w in item[2].split() if not w.startswith("--")]
            alias = words[2] if len(words) > 2 and words[1].upper() == "AS" else ""
            out.append((words[0] if words else "", alias, [item]))
        elif out:
            out[-1][2].append(item)
    return out


def final_stage(instructions):
    """What the shipped image is made of: the last stage, with the stages it
    is built FROM before it."""
    every = stages(instructions)
    if not every:
        return []
    image, _, body = every[-1]
    names = {alias.lower(): (base, steps) for base, alias, steps in every if alias}
    seen = set()
    while image.lower() in names and image.lower() not in seen:
        seen.add(image.lower())
        image, steps = names[image.lower()]
        body = steps + body
    return body


def external_images(instructions):
    """[(line, image)] pulled from a registry: no stage names, no variables."""
    every = stages(instructions)
    names = {alias.lower() for _, alias, _ in every if alias} | {"scratch"}
    return [(steps[0][0], image) for image, _, steps in every
            if image and image.lower() not in names and "$" not in image]


def check_dockerfiles(project, problems_in, passed, failed):
    """Runs ``problems_in(instructions)`` over every Dockerfile; it yields
    (line, what is wrong)."""
    found = dockerfiles(project)
    found = {p: i for p, i in found.items() if any(word == "FROM" for _, word, _ in i)}
    if not found:
        return not_applicable("no Dockerfile")
    problems = [f"{path}:{line}: {wrong}" for path, steps in found.items() for line, wrong in problems_in(steps)]
    return verdict(problems, max(len(found), len(problems)) if problems else len(found), passed, failed)

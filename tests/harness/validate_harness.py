"""Check repository skill entrypoints, routing, and local documentation links."""

import argparse
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit


SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
ROUTE = re.compile(r"`((?:[\w-]+/)?\.agents/skills/[\w-]+)`")
LINK = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^)\n]+)\)")
PROJECT_INSTRUCTION_BUDGET = 32 * 1024
AGENTS_CHARACTER_LIMIT = 10_000
SKILL_CHARACTER_LIMIT = 7_000


def skill_directories(root):
    directories = [root / ".agents" / "skills"]
    directories.extend(sorted(root.glob("*/.agents/skills")))
    return sorted(path for directory in directories if directory.is_dir()
                  for path in directory.iterdir() if path.is_dir())


def document_lines(content):
    fence = None
    for number, line in enumerate(content.splitlines(), 1):
        marker = re.match(r"^\s*(`{3,}|~{3,})(.*)$", line)
        if marker:
            token, suffix = marker.groups()
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and not suffix.strip():
                fence = None
            continue
        if fence is None:
            yield number, line


def scalar(frontmatter, key):
    matches = re.findall(rf"^{key}:[ \t]*(.*)$", frontmatter, re.MULTILINE)
    if len(matches) != 1:
        raise ValueError(f"expected exactly one nonempty {key} field")
    value = matches[0].strip()
    if not value:
        raise ValueError(f"empty {key}")
    if value.startswith(('"', "'")):
        if len(value) < 2 or value[-1] != value[0]:
            raise ValueError(f"unterminated quoted {key}")
        value = value[1:-1]
    elif re.search(r":\s|\s#", value) or value[0] in "[{|>&*!%@`":
        raise ValueError(f"use a quoted single-line scalar for {key}")
    if not value.strip():
        raise ValueError(f"empty {key}")
    return value


def validate_skill(path):
    entry = path / "SKILL.md"
    if not entry.is_file():
        return ["missing SKILL.md"]

    content = entry.read_text(encoding="utf-8")
    errors = []
    if len(content) > SKILL_CHARACTER_LIMIT:
        errors.append(f"SKILL.md uses {len(content)} characters, "
                      f"exceeding the {SKILL_CHARACTER_LIMIT}-character limit")
    match = re.match(r"\A---\n(.*?)\n---(?:\n|$)", content, re.DOTALL)
    if not match:
        return [*errors, "missing or invalid YAML frontmatter delimiters"]

    try:
        name = scalar(match.group(1), "name")
        description = scalar(match.group(1), "description")
        if not SKILL_NAME.fullmatch(name) or len(name) > 64 or name != path.name:
            errors.append(f"name must match skill directory: {path.name}")
        if len(description) > 1024 or "<" in description or ">" in description:
            errors.append("invalid description length or angle brackets")
        if description.startswith("[TODO:"):
            errors.append("unfinished description")
    except ValueError as error:
        errors.append(str(error))

    for number, line in document_lines(content[match.end():]):
        if re.fullmatch(r"\s*\[TODO:[^\]]*\]\s*", line):
            errors.append(f"unfinished body placeholder at body line {number}")

    metadata = path / "agents" / "openai.yaml"
    if metadata.is_file():
        prompt = re.findall(r"^\s+default_prompt:\s*(.+)$",
                            metadata.read_text(encoding="utf-8"), re.MULTILINE)
        if prompt and (len(prompt) != 1 or not re.search(
                rf"\${re.escape(path.name)}(?![a-z0-9-])", prompt[0])):
            errors.append("agents/openai.yaml default_prompt must reference this skill")
    return errors


def local_links(path, root):
    for line_number, line in document_lines(path.read_text(encoding="utf-8")):
        for match in LINK.finditer(line):
            destination = match.group(1).strip().strip("<>")
            parsed = urlsplit(destination)
            if parsed.scheme or parsed.netloc:
                continue
            target = (path.parent / unquote(parsed.path)).resolve() if parsed.path else path
            if not target.is_relative_to(root):
                yield f"line {line_number}: local link escapes repository: {destination}"
            elif not target.exists():
                yield f"line {line_number}: missing local link: {destination}"
            elif parsed.fragment and target.is_file() and target.suffix == ".md":
                headings = [re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
                            for _, text in document_lines(target.read_text(encoding="utf-8"))
                            if (heading := re.sub(r"^#{1,6}\s+", "", text)) != text]
                if unquote(parsed.fragment) not in headings:
                    yield f"line {line_number}: missing heading: {destination}"


def validate(root):
    root = root.resolve()
    skills = skill_directories(root)
    errors = []
    names = set()
    for skill in skills:
        relative = skill.relative_to(root).as_posix()
        if skill.name in names:
            errors.append(f"{relative}: duplicate skill name")
        names.add(skill.name)
        errors.extend(f"{relative}: {error}" for error in validate_skill(skill))

    instructions = root / "AGENTS.md"
    routes = []
    if instructions.is_file():
        for _, line in document_lines(instructions.read_text(encoding="utf-8")):
            if line.lstrip().startswith("|"):
                routes.extend(ROUTE.findall(line))
    else:
        errors.append("missing root AGENTS.md")
    expected = {skill.relative_to(root).as_posix() for skill in skills}
    for path in sorted(expected - set(routes)):
        errors.append(f"AGENTS.md: missing skill route: {path}")
    for path in sorted(set(routes) - expected):
        errors.append(f"AGENTS.md: unknown skill route: {path}")
    for path in sorted(set(routes)):
        if routes.count(path) > 1:
            errors.append(f"AGENTS.md: duplicate skill route: {path}")

    project_instructions = {path for path in root.rglob("AGENTS.md")
                            if path.is_file() and ".git" not in path.relative_to(root).parts}
    for path in sorted(project_instructions):
        characters = len(path.read_text(encoding="utf-8"))
        if characters > AGENTS_CHARACTER_LIMIT:
            errors.append(f"{path.relative_to(root).as_posix()}: uses {characters} characters, "
                          f"exceeding the {AGENTS_CHARACTER_LIMIT}-character limit")
    instruction_bytes = sum(path.stat().st_size for path in project_instructions)
    if instruction_bytes > PROJECT_INSTRUCTION_BUDGET:
        errors.append(f"AGENTS.md: combined instructions use {instruction_bytes} bytes, "
                      f"exceeding the {PROJECT_INSTRUCTION_BUDGET}-byte budget")

    documents = {instructions, root / "README.md", *project_instructions}
    documents.update((root / "docs" / "agent-guidance").rglob("*.md"))
    documents.update(file for skill in skills for file in skill.rglob("*.md"))
    documents.update((root / "tests" / "harness").rglob("*.md"))
    existing = sorted(path for path in documents if path.is_file())
    for document in existing:
        errors.extend(f"{document.relative_to(root).as_posix()}: {error}"
                      for error in local_links(document, root))

    return len(skills), len(existing), errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    skills, documents, errors = validate(args.root)
    for error in errors:
        print(error)
    print(f"Checked {skills} skills and {documents} Markdown files: {len(errors)} error(s).")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())

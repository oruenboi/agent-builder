"""Validate local project records without modifying them or contacting a service."""

import json
from pathlib import Path, PureWindowsPath


TASK_STATES = {"todo", "in_progress", "blocked", "waiting", "done", "cancelled"}
SCAFFOLD_FILES = (
    "AGENTS.md", "docs/brief.md", "devplan/todo.md", "wiki/AGENTS.md", "raw/AGENTS.md",
)
RECORD_TYPES = {
    "project.json": dict,
    "registry/agents.json": list,
    "workflows/catalog.json": list,
    "docs/communication-contract.json": dict,
    "docs/task-tracking.json": dict,
}


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def local_tracker_path(project, source):
    """Resolve a configured, project-relative JSON path; never use a fallback."""
    if not nonempty(source) or "\\" in source or ":" in source:
        raise ValueError("source_of_truth must be a project-relative JSON path using forward slashes")
    relative = Path(source)
    if (relative.is_absolute() or PureWindowsPath(source).is_absolute()
            or ".." in relative.parts or relative.suffix.lower() != ".json"):
        raise ValueError("source_of_truth must be a project-relative JSON path")
    root = Path(project).resolve()
    candidate = root / relative
    if candidate.is_symlink() or not candidate.resolve().is_relative_to(root):
        raise ValueError("source_of_truth must not be a symlink or resolve outside the project")
    if candidate.resolve() in {(root / path).resolve() for path in RECORD_TYPES}:
        raise ValueError("source_of_truth must not point to another project record")
    return candidate


def task_errors(data):
    if not isinstance(data, dict):
        return ["must contain a JSON object"]
    errors = []
    if type(data.get("revision")) is not int or data["revision"] < 0:
        errors.append("revision must be a nonnegative integer")
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        return errors + ["tasks must be an array"]
    _, id_errors = record_ids(tasks, "task_id")
    errors.extend(id_errors)
    for i, task in enumerate(tasks):
        if not isinstance(task, dict):
            continue
        for field in ("title", "owner"):
            if not nonempty(task.get(field)):
                errors.append(f"entry {i + 1}: {field} must be nonempty text")
        status = task.get("status")
        if not isinstance(status, str) or status not in TASK_STATES:
            errors.append(f"entry {i + 1}: invalid task status")
    return errors


def record_ids(items, key):
    ids, errors = set(), []
    for i, item in enumerate(items, 1):
        value = item.get(key) if isinstance(item, dict) else None
        if not nonempty(value):
            errors.append(f"entry {i}: {key} must be nonempty text")
        elif value in ids:
            errors.append(f"entry {i}: duplicate {key} {value!r}")
        else:
            ids.add(value)
    return ids, errors


def validate(target):
    root = Path(target)
    errors = [f"{path}: missing file" for path in SCAFFOLD_FILES if not (root / path).is_file()]

    def read(path, expected):
        try:
            data = json.loads((root / path).read_text(encoding="utf-8"))
        except FileNotFoundError:
            errors.append(f"{path}: missing file")
            return None
        except (OSError, ValueError) as exc:
            errors.append(f"{path}: cannot read JSON ({exc})")
            return None
        if not isinstance(data, expected):
            errors.append(f"{path}: expected a JSON {('object' if expected is dict else 'array')}")
            return None
        return data

    records = {path: read(path, kind) for path, kind in RECORD_TYPES.items()}
    project = records["project.json"]
    if project is not None and not nonempty(project.get("name")):
        errors.append("project.json: name must be nonempty text")
    agents = records["registry/agents.json"]
    flows = records["workflows/catalog.json"]
    identities, problems = record_ids(agents or [], "agent_id")
    errors.extend(f"registry/agents.json: {problem}" for problem in problems)
    _, problems = record_ids(flows or [], "workflow_id")
    errors.extend(f"workflows/catalog.json: {problem}" for problem in problems)

    def check_agent(path, agent, label, *, unassigned=False):
        if not nonempty(agent):
            errors.append(f"{path}: {label} must be nonempty text")
        elif agents is not None and not (unassigned and agent == "unassigned") and agent not in identities:
            errors.append(f"{path}: {label} references unknown agent {agent!r}")

    for i, flow in enumerate(flows or [], 1):
        if isinstance(flow, dict) and "owner_agent_id" in flow:
            check_agent("workflows/catalog.json", flow["owner_agent_id"], f"entry {i} owner_agent_id")
    path = "docs/communication-contract.json"
    c = records[path]
    if c is not None:
        check_agent(path, c.get("agent_id"), "agent_id", unassigned=True)
        for field in ("inbound_channels", "outbound_recipients", "required_context"):
            if not isinstance(c.get(field), list):
                errors.append(f"{path}: {field} must be an array")
        if not nonempty(c.get("authority")):
            errors.append(f"{path}: authority must be nonempty text")

    path = "docs/task-tracking.json"
    cfg = records[path]
    if cfg is not None:
        if cfg.get("mode") == "local":
            try:
                task_path = local_tracker_path(root, cfg.get("source_of_truth")).relative_to(root.resolve())
            except (ValueError, OSError, RuntimeError) as exc:
                errors.append(f"{path}: {exc}")
            else:
                data = read(task_path, dict)
                if data is not None:
                    errors.extend(f"{task_path}: {problem}" for problem in task_errors(data))
        elif cfg.get("mode") == "builtin":
            if not nonempty(cfg.get("source_of_truth")):
                errors.append(f"{path}: builtin tracker requires a named source_of_truth")
        else:
            errors.append(f"{path}: mode must be local or builtin")
    return errors

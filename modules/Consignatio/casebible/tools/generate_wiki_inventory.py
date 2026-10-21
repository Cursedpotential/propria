#!/usr/bin/env python3
"""Generate the Case Vault tool wiki from manifests, source docstrings and live registries.

Inputs: plugin marketplace root, output folder, and optional live-registry flag.
Outputs: Obsidian Markdown, JSON inventory, CSV command index and source hashes.
Side effects: writes only the selected documentation output directory; reads registries.
Choose this for documentation discovery, never for indexing corpora or executing tools.
Byline: Codex · GPT-6 · 2026-10-04.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib.util
import json
import re
import tomllib
from datetime import datetime, timezone
from pathlib import Path

IGNORE = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', 'to_be_deleted', '_stale', '.codex-plugin'}
DATE = '2026-10-06'
BYLINE = 'Codex · GPT-6 Luna · 2026-10-06 — generated from the cited sources.'
PROJECT_ROOT = Path(__file__).resolve().parents[4]
CONSIGNATIO_SOURCE_ROOTS = (
    'modules/Consignatio/casebible/tools',
    'modules/Consignatio/Intake/backend/src/casebible_index',
)


def origin(path: Path, line: int = 1) -> dict:
    """Identify source bytes and a pinpoint; input path/line, output citation, read only.

    Choose this for inventory evidence rather than inferring truth from a URL.
    """
    return {'path': path.as_posix(), 'line': line, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def frontmatter(path: Path) -> dict:
    """Read descriptive Markdown metadata; input note, output fields, no writes.

    Choose for skill/command identity, not runtime invocation validation.
    """
    text = path.read_text(encoding='utf-8-sig')
    if not text.startswith('---'):
        return {'description': next((x.lstrip('# ') for x in text.splitlines() if x.strip()), '')}
    block = text.split('---', 2)[1]
    try:
        import yaml
        value = yaml.safe_load(block)
        return value if isinstance(value, dict) else {}
    except Exception as exc:
        result = {'metadata_parse_note': f'Frontmatter fallback: {type(exc).__name__}'}
        for key in ('name', 'description', 'argument-hint'):
            match = re.search(rf'^{re.escape(key)}:\s*(.*?)(?=\n[\w-]+:|\Z)', block, re.M | re.S)
            if match:
                result[key] = ' '.join(match.group(1).strip().strip('"\'').split())
        return result


def cell(value) -> str:
    """Escape a table cell; input arbitrary value, output Markdown text, no side effects.

    Choose for short inventory rows; full descriptions stay in the JSON and detail pages.
    """
    return ' '.join(str(value if value is not None and value != '' else '—').split()).replace('|', '\\|').replace('`', "'")


def citation(value: dict) -> str:
    """Render a source locator; input source identity, output link and hash, no writes.

    Choose for per-item verification references.
    """
    return f"[{Path(value['path']).name}:{value['line']}](<{value['path']}:{value['line']}>) · SHA-256 `{value['sha256']}`"


def note(title: str, body: str, status: str = 'SOURCE_VERIFIED') -> str:
    """Wrap an Obsidian note; input title/body/status, output Markdown, no writes.

    Choose for generated wiki pages; human guides may supply their own frontmatter.
    """
    return (f'---\ntitle: {json.dumps(title)}\ntype: tool-reference\nstatus: {status}\n'
            f'date: {DATE}\ngenerated_by: "Codex / GPT-6"\nrevision: 1\n'
            'tags: [propria, tools, wiki]\n---\n\n'
            f'# {title}\n\n> _Byline: {BYLINE}_\n\n{body}\n')


def python_surface(path: Path) -> dict:
    """Extract Python tool declarations and CLI flags without importing application code.

    Inputs: source path. Outputs: descriptions, tool signatures, flags and citations.
    Side effects: none. Choose for discovery when executing unknown scripts would be unsafe.
    """
    tree = ast.parse(path.read_text(encoding='utf-8-sig'))
    tools, flags, arguments, subcommands = [], [], [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'add_argument':
            names = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            flags.extend(names)
            contract = {'names': names, 'source_line': node.lineno}
            for keyword in node.keywords:
                if keyword.arg in {'help', 'required', 'nargs', 'choices', 'action', 'dest'}:
                    try:
                        contract[keyword.arg] = ast.literal_eval(keyword.value)
                    except (ValueError, TypeError):
                        contract[keyword.arg] = 'computed in source'
                elif keyword.arg == 'type':
                    contract['type'] = ast.unparse(keyword.value)
            arguments.append(contract)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'add_parser' and node.args:
            if isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                item = {'name': node.args[0].value, 'source_line': node.lineno}
                for keyword in node.keywords:
                    if keyword.arg in {'help', 'description'} and isinstance(keyword.value, ast.Constant):
                        item[keyword.arg] = keyword.value.value
                subcommands.append(item)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            decorated = [ast.unparse(d.func if isinstance(d, ast.Call) else d) for d in node.decorator_list]
            if any(d.endswith('.tool') or d == 'tool' for d in decorated):
                name = node.name
                for decorator in node.decorator_list:
                    if isinstance(decorator, ast.Call):
                        for keyword in decorator.keywords:
                            if keyword.arg == 'name' and isinstance(keyword.value, ast.Constant):
                                name = keyword.value.value
                parameters = [{'name': a.arg, 'type': ast.unparse(a.annotation) if a.annotation else 'not declared'}
                              for a in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs) if a.arg not in {'self', 'cls'}]
                tools.append({'name': name, 'description': ast.get_docstring(node) or 'Missing docstring.',
                              'parameters': parameters, 'source': origin(path, node.lineno), 'status': 'source declaration; invocation not tested'})
        # The Search stdio server builds its explicit MCP catalog with tool(name, description, ...).
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'tool' and len(node.args) >= 2:
            if all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in node.args[:2]):
                tools.append({'name': node.args[0].value, 'description': node.args[1].value,
                              'parameters': [], 'source': origin(path, node.lineno), 'status': 'source catalog; invocation not tested'})
    return {'description': ast.get_docstring(tree) or 'Missing module docstring.', 'tools': tools,
            'flags': sorted(set(flags)), 'arguments': arguments, 'subcommands': subcommands, 'source': origin(path),
            'entry_point': any(isinstance(n, ast.If) and '__name__' in ast.unparse(n.test) for n in tree.body)}


def _literal_constants(tree: ast.Module) -> dict[str, object]:
    """Resolve module-level literal constants without importing the source module.

    Inputs: parsed Python module. Output: names whose assignments safely resolve through literals.
    Effects: none. Choose for static decorator names, never execute application code.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    pending: dict[str, ast.expr] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                pending[target.id] = node.value
    resolved: dict[str, object] = {}
    for _ in range(len(pending) + 1):
        changed = False
        for name, expression in pending.items():
            if name in resolved:
                continue
            try:
                value = ast.literal_eval(expression)
            except (ValueError, TypeError):
                if isinstance(expression, ast.Name) and expression.id in resolved:
                    value = resolved[expression.id]
                else:
                    continue
            resolved[name] = value
            changed = True
        if not changed:
            break
    return resolved


def _doc_contract(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict:
    """Separate a callable docstring's summary and documented contract sections.

    Inputs: Python function node. Output: summary, inputs, outputs, effects and sibling-choice text.
    Effects: none. Choose to retain implementation-authored documentation verbatim by section.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    text = ast.get_docstring(node, clean=True) or ''
    lines = text.splitlines()
    summary = next((line.strip() for line in lines if line.strip()), 'Missing docstring.')
    sections: dict[str, list[str]] = {}
    active = None
    for line in lines[1:]:
        match = re.match(r'^\s*(Inputs|Outputs|Side effects|Effects)\s*:\s*(.*)$', line, re.I)
        choose_match = re.match(r'^\s*(Choose(?:\s+(?:when|this|for|as))?|When to choose)(?:\s*:\s*|\s+)(.*)$', line, re.I)
        match = match or choose_match
        if match:
            label = match.group(1).lower()
            active = 'choose' if label.startswith('choose') or label == 'when to choose' else 'effects' if label in {'effects', 'side effects'} else label
            sections.setdefault(active, [])
            if match.group(2).strip():
                value = match.group(2).strip()
                if active == 'choose' and label.startswith('choose '):
                    value = label.removeprefix('choose ') + ' ' + value
                sections[active].append(value)
        elif active and line.strip():
            sections[active].append(line.strip())
    return {'summary': summary, 'docstring': text,
            'inputs': '\n'.join(sections.get('inputs', [])) or 'Not documented.',
            'outputs': '\n'.join(sections.get('outputs', [])) or 'Not documented.',
            'effects': '\n'.join(sections.get('effects', [])) or 'Not documented.',
            'choose': '\n'.join(sections.get('choose', [])) or 'Not documented.'}


def _registered_name(decorator: ast.expr, function_name: str, constants: dict[str, object], kind: str) -> dict | None:
    """Resolve a Temporal registration name from one decorator without executing code.

    Inputs: decorator AST, function name, safe literal constants, and activity/workflow kind.
    Output: resolved name with explicit resolution status. Effects: none.
    Choose for Temporal declarations; unresolved expressions stay visible instead of guessed.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    expression = decorator.func if isinstance(decorator, ast.Call) else decorator
    spelled = ast.unparse(expression)
    if not (spelled.endswith(f'{kind}.defn') or spelled == f'_{kind}_defn'):
        return None
    if not isinstance(decorator, ast.Call):
        return {'name': function_name, 'name_resolution': 'function-name default'}
    name_node = next((keyword.value for keyword in decorator.keywords if keyword.arg == 'name'), None)
    if name_node is None and decorator.args:
        name_node = decorator.args[0]
    if name_node is None:
        return {'name': function_name, 'name_resolution': 'function-name default'}
    try:
        value = ast.literal_eval(name_node)
    except (ValueError, TypeError):
        if isinstance(name_node, ast.Name) and name_node.id in constants:
            value = constants[name_node.id]
        else:
            value = None
    if isinstance(value, str):
        return {'name': value, 'name_resolution': 'literal' if isinstance(name_node, ast.Constant) else 'module literal constant'}
    return {'name': f'UNRESOLVED: {ast.unparse(name_node)}', 'name_resolution': 'unresolved expression'}


_UNRESOLVED_VALUE = object()


def _static_value(expression: ast.expr, constants: dict[str, object], environment: dict[str, object]) -> tuple[bool, object]:
    """Resolve literals, loop bindings and safe string concatenation without evaluating source.

    Inputs: expression AST and static module/loop bindings. Outputs: resolved flag and literal value.
    Effects: none. Choose for generated registration names that are not decorators.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    try:
        return True, ast.literal_eval(expression)
    except (ValueError, TypeError):
        pass
    if isinstance(expression, ast.Name):
        if expression.id in environment:
            value = environment[expression.id]
            return (value is not _UNRESOLVED_VALUE), value
        if expression.id in constants:
            return True, constants[expression.id]
        return False, _UNRESOLVED_VALUE
    if isinstance(expression, ast.BinOp) and isinstance(expression.op, ast.Add):
        left_ok, left = _static_value(expression.left, constants, environment)
        right_ok, right = _static_value(expression.right, constants, environment)
        if left_ok and right_ok and isinstance(left, str) and isinstance(right, str):
            return True, left + right
    return False, _UNRESOLVED_VALUE


def _call_registration(call: ast.Call) -> tuple[str, ast.Call] | None:
    """Recognize Temporal decorator-factory calls applied directly to a callable.

    Inputs: AST call. Output: activity/workflow kind and the inner defn call, or none.
    Effects: none. Choose for `activity.defn(...)(handler)` and `workflow.defn(...)(Class)` forms.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    if not isinstance(call.func, ast.Call):
        return None
    expression = ast.unparse(call.func.func)
    for kind in ('activity', 'workflow'):
        if expression.endswith(f'{kind}.defn') or expression == f'_{kind}_defn':
            return kind, call.func
    return None


def _registered_call_records(tree: ast.Module, path: Path, root: Path,
                             constants: dict[str, object]) -> tuple[list[dict], list[dict], list[dict]]:
    """Inventory direct Temporal registrations, statically expanding literal loops only.

    Inputs: parsed source and literal bindings. Outputs: registered Activity/Workflow rows and unresolved rows.
    Effects: none; source is parsed only. Choose for factory registrations that decorator scanning cannot see.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    functions = {node.name: node for node in ast.walk(tree)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    classes = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)}
    activities: list[dict] = []
    workflows: list[dict] = []
    unresolved: list[dict] = []

    def visit(node: ast.AST, environment: dict[str, object]) -> None:
        if isinstance(node, ast.For):
            ok, iterable = _static_value(node.iter, constants, environment)
            if isinstance(node.target, ast.Name):
                if ok and isinstance(iterable, (tuple, list)):
                    for item in iterable:
                        nested = dict(environment)
                        nested[node.target.id] = item
                        for child in node.body:
                            visit(child, nested)
                else:
                    nested = dict(environment)
                    nested[node.target.id] = _UNRESOLVED_VALUE
                    for child in node.body:
                        visit(child, nested)
            else:
                for child in node.body:
                    visit(child, environment)
            for child in node.orelse:
                visit(child, environment)
            return

        if isinstance(node, ast.Call):
            registration = _call_registration(node)
            if registration:
                kind, definition = registration
                name_node = next((item.value for item in definition.keywords if item.arg == 'name'), None)
                if name_node is None and definition.args:
                    name_node = definition.args[0]
                if name_node is None:
                    target_name = ast.unparse(node.args[0]) if node.args else 'unknown callable'
                    resolved_name, resolution = target_name, 'callable-name default'
                else:
                    ok, value = _static_value(name_node, constants, environment)
                    resolved_name = value if ok and isinstance(value, str) else f'UNRESOLVED: {ast.unparse(name_node)}'
                    resolution = ('literal registration expression' if ok and isinstance(value, str)
                                  else 'unresolved expression')
                target = node.args[0] if node.args else None
                target_name = target.id if isinstance(target, ast.Name) else None
                target_node = (functions.get(target_name) if kind == 'activity' else classes.get(target_name))
                if target_node is None or resolution == 'unresolved expression':
                    source = origin(path, node.lineno) | {'path': path.relative_to(root).as_posix()}
                    row = {'name': resolved_name, 'category': f'unresolved_temporal_{kind}',
                           'summary': 'Registration found; callable or name could not be statically resolved.',
                           'docstring': '', 'inputs': 'Not documented.', 'outputs': 'Not documented.',
                           'effects': 'Not documented.', 'choose': 'Not documented.',
                           'signature': ast.unparse(node), 'name_resolution': resolution,
                           'source': source, 'registration_source': dict(source)}
                    unresolved.append(row)
                elif kind == 'activity':
                    row = _callable_record(path, root, target_node, resolved_name,
                                           'temporal_activity', resolution)
                    row['registration_source'] = origin(path, node.lineno) | {'path': path.relative_to(root).as_posix()}
                    # The wrapper docstring describes the registered factory; preserve the
                    # called handler's contract separately when it is statically identifiable.
                    handlers = {call.func.id for call in ast.walk(target_node)
                                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                                and call.func.id in functions and call.func.id != target_node.name}
                    if len(handlers) == 1:
                        handler = functions[next(iter(handlers))]
                        handler_row = _callable_record(path, root, handler, handler.name, 'activity_handler')
                        row['handler_contract'] = {key: handler_row[key] for key in
                            ('summary', 'docstring', 'inputs', 'outputs', 'effects', 'choose', 'signature', 'source')}
                    activities.append(row)
                else:
                    row = _workflow_class_record(path, root, target_node, resolved_name, resolution)
                    row['registration_source'] = origin(path, node.lineno) | {'path': path.relative_to(root).as_posix()}
                    workflows.append(row)

        if isinstance(node, ast.For):
            return
        for child in ast.iter_child_nodes(node):
            visit(child, environment)

    visit(tree, {})
    return activities, workflows, unresolved


def _callable_record(path: Path, root: Path, node: ast.FunctionDef | ast.AsyncFunctionDef,
                     name: str, category: str, name_resolution: str | None = None) -> dict:
    """Build a provenance-bearing callable row from one AST function declaration.

    Inputs: source file/root, function AST, registered or callable name and category.
    Output: docstring contract, signature and path/line/SHA-256 source identity. Effects: none.
    Choose instead of runtime introspection so discovery never imports project code.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    contract = _doc_contract(node)
    prefix = 'async def ' if isinstance(node, ast.AsyncFunctionDef) else 'def '
    row = {'name': name, 'category': category, **contract,
           'signature': f'{prefix}{node.name}({ast.unparse(node.args)})',
           'source': origin(path, node.lineno) | {'path': path.relative_to(root).as_posix()}}
    if name_resolution:
        row['name_resolution'] = name_resolution
    return row


def _workflow_class_record(path: Path, root: Path, node: ast.ClassDef, name: str,
                           name_resolution: str | None = None) -> dict:
    """Describe a Temporal workflow class from its class and @workflow.run docstrings.

    Inputs: workflow class AST and resolved registered name. Output: contract and declaration locator.
    Effects: none. Choose for the Python Temporal SDK's class-based workflow declarations.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    run_method = next((member for member in node.body
                       if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
                       and any(ast.unparse(item.func if isinstance(item, ast.Call) else item).endswith('workflow.run')
                               for item in member.decorator_list)), None)
    if run_method is None:
        run_method = next((member for member in node.body
                           if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
                           and member.name == 'run'), None)
    contract_node = run_method or node
    contract = _doc_contract(contract_node) if isinstance(contract_node, (ast.FunctionDef, ast.AsyncFunctionDef)) else None
    if contract is None:
        text = ast.get_docstring(node, clean=True) or ''
        contract = {'summary': next((line.strip() for line in text.splitlines() if line.strip()), 'Missing docstring.'),
                    'docstring': text, 'inputs': 'Not documented.', 'outputs': 'Not documented.',
                    'effects': 'Not documented.', 'choose': 'Not documented.'}
    signature = (f'{"async def" if isinstance(run_method, ast.AsyncFunctionDef) else "def"} '
                 f'{node.name}.{run_method.name}({ast.unparse(run_method.args)})') if run_method else f'class {node.name}'
    row = {'name': name, 'category': 'temporal_workflow', **contract, 'signature': signature,
           'source': origin(path, node.lineno) | {'path': path.relative_to(root).as_posix()}}
    if name_resolution:
        row['name_resolution'] = name_resolution
    return row


def consignatio_inventory(project_root: Path) -> dict:
    """Discover custom Consignatio Python tools, Temporal declarations and human CLI commands.

    Inputs: Propria project root. Outputs: AST-derived declarations from exactly two allowlisted roots.
    Effects: bounded source reads only; does not import, execute, or scan the monorepo generally.
    Choose for the current Consignatio tool inventory alongside, not instead of, plugin/live inventories.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    root = project_root.resolve()
    expected = [root / relative for relative in CONSIGNATIO_SOURCE_ROOTS]
    result = {'source_roots': [path.relative_to(root).as_posix() for path in expected],
              'mcp_tools': [], 'temporal_activities': [], 'temporal_workflows': [],
              'human_commands': [], 'unresolved_declarations': [], 'errors': []}
    for source_root in expected:
        if not source_root.is_dir():
            result['errors'].append(f'Allowlisted source root missing: {source_root.relative_to(root).as_posix()}')
            continue
        for path in sorted(source_root.rglob('*.py')):
            relative = path.relative_to(source_root)
            if any(part in IGNORE or part.startswith('test') for part in relative.parts):
                continue
            try:
                tree = ast.parse(path.read_text(encoding='utf-8-sig'))
            except (SyntaxError, UnicodeError) as exc:
                result['errors'].append(f'{path.relative_to(root).as_posix()}: {type(exc).__name__}')
                continue
            constants = _literal_constants(tree)
            source_has_cli = False
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    for decorator in node.decorator_list:
                        registered = _registered_name(decorator, node.name, constants, 'workflow')
                        if registered is None:
                            continue
                        row = _workflow_class_record(path, root, node, registered['name'], registered['name_resolution'])
                        (result['unresolved_declarations'] if registered['name_resolution'] == 'unresolved expression'
                         else result['temporal_workflows']).append(row)
                    continue
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in node.decorator_list:
                    registered = _registered_name(decorator, node.name, constants, 'activity')
                    if registered is not None:
                        row = _callable_record(path, root, node, registered['name'], 'temporal_activity', registered['name_resolution'])
                        (result['unresolved_declarations'] if registered['name_resolution'] == 'unresolved expression'
                         else result['temporal_activities']).append(row)
                        continue
                    registered = _registered_name(decorator, node.name, constants, 'workflow')
                    if registered is not None:
                        row = _callable_record(path, root, node, registered['name'], 'temporal_workflow', registered['name_resolution'])
                        (result['unresolved_declarations'] if registered['name_resolution'] == 'unresolved expression'
                         else result['temporal_workflows']).append(row)
                        continue
                    decorated = ast.unparse(decorator.func if isinstance(decorator, ast.Call) else decorator)
                    if decorated.endswith('.tool') or decorated == 'tool':
                        declared_name = next((keyword.value for keyword in decorator.keywords if keyword.arg == 'name'), None) if isinstance(decorator, ast.Call) else None
                        if declared_name is None:
                            registered_tool_name = {'name': node.name, 'name_resolution': None}
                        else:
                            try:
                                literal_name = ast.literal_eval(declared_name)
                            except (ValueError, TypeError):
                                literal_name = constants.get(declared_name.id) if isinstance(declared_name, ast.Name) else None
                            registered_tool_name = ({'name': literal_name, 'name_resolution': 'literal or module literal constant'}
                                                    if isinstance(literal_name, str) else
                                                    {'name': f'UNRESOLVED: {ast.unparse(declared_name)}', 'name_resolution': 'unresolved expression'})
                        record = _callable_record(path, root, node, registered_tool_name['name'], 'mcp_tool', registered_tool_name['name_resolution'])
                        (result['unresolved_declarations'] if registered_tool_name['name_resolution'] == 'unresolved expression'
                         else result['mcp_tools']).append(record)
                    if decorated.endswith('.command') or decorated in {'click.command', 'click.group'}:
                        source_has_cli = True
            surface = python_surface(path)
            decorator_calls = {id(decorator) for node in ast.walk(tree)
                               if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                               for decorator in node.decorator_list if isinstance(decorator, ast.Call)}
            for call in ast.walk(tree):
                if (not isinstance(call, ast.Call) or id(call) in decorator_calls
                        or not isinstance(call.func, ast.Name) or call.func.id != 'tool' or len(call.args) < 2
                        or not all(isinstance(arg, ast.Constant) and isinstance(arg.value, str) for arg in call.args[:2])):
                    continue
                description = call.args[1].value
                result['mcp_tools'].append({'name': call.args[0].value, 'category': 'mcp_tool',
                    'summary': description.splitlines()[0] if description else 'Missing docstring.', 'docstring': description,
                    'inputs': 'Schema is declared at this source locator.', 'outputs': 'Not documented.',
                    'effects': 'Not documented.', 'choose': 'Not documented.', 'signature': ast.unparse(call),
                    'source': origin(path, call.lineno) | {'path': path.relative_to(root).as_posix()}})
            if surface['flags'] or surface['subcommands'] or surface['entry_point'] or source_has_cli:
                main_node = next((node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == 'main'), None)
                line = main_node.lineno if main_node else 1
                if main_node:
                    contract = _doc_contract(main_node)
                else:
                    summary = ast.get_docstring(tree) or 'Missing docstring.'
                    contract = {'summary': summary.splitlines()[0], 'docstring': summary,
                                'inputs': 'Not documented.', 'outputs': 'Not documented.',
                                'effects': 'Not documented.', 'choose': 'Not documented.'}
                result['human_commands'].append({'name': path.relative_to(root).as_posix(), 'category': 'python_cli',
                    **contract, 'invocation': f'python "{path.as_posix()}" --help',
                    'flags': surface['flags'], 'arguments': surface['arguments'], 'subcommands': surface['subcommands'],
                    'source': origin(path, line) | {'path': path.relative_to(root).as_posix()}})
            registered_activities, registered_workflows, unresolved_calls = _registered_call_records(
                tree, path, root, constants)
            result['temporal_activities'].extend(registered_activities)
            result['temporal_workflows'].extend(registered_workflows)
            result['unresolved_declarations'].extend(unresolved_calls)
    return result


def plugin_inventory(root: Path, registration: dict, installed: dict) -> dict:
    """Inventory one plugin from its declared source, excluding runtime and retired trees.

    Inputs: marketplace root, registration, installed-name sets. Outputs: exposed surfaces.
    Side effects: source reads only. Choose for catalog discovery, not service-health claims.
    """
    base = (root / registration['source']).resolve()
    result = {'name': registration['name'], 'version': registration.get('version'),
              'description': registration.get('description', ''), 'source_root': base.as_posix(),
              'registered': registration.get('registered', True),
              'installed_in': [app for app, names in installed.items() if registration['name'] in names],
              'skills': [], 'commands': [], 'agents': [], 'mcp_tools': [], 'mcp_servers': [], 'scripts': [], 'cli_entries': [], 'errors': []}
    if not base.exists():
        result['errors'].append('Declared source directory missing.'); return result
    for kind, pattern in [('skills', 'skills/**/SKILL.md'), ('commands', 'commands/**/*.md'), ('agents', 'agents/**/*.md')]:
        for path in sorted(base.glob(pattern)):
            if any(part in IGNORE for part in path.relative_to(base).parts):
                continue
            meta = frontmatter(path)
            if meta.get('metadata_parse_note'):
                result['errors'].append(f"{path.relative_to(base).as_posix()}: {meta['metadata_parse_note']}")
            result[kind].append({'name': meta.get('name') or (path.parent.name if kind == 'skills' else path.stem),
                                 'description': meta.get('description', 'Description not supplied.'),
                                 'argument_hint': meta.get('argument-hint'), 'source': origin(path),
                                 'invocation': f"/{registration['name']}:{path.stem}" if kind == 'commands' else None})
    for filename in ('.mcp.json', '.codex-plugin/mcp.json'):
        path = base / filename
        if path.exists():
            try:
                config = json.loads(path.read_text(encoding='utf-8-sig'))
                for name, server in config.get('mcpServers', {}).items():
                    result['mcp_servers'].append({'name': name, 'transport': server.get('type') or ('stdio' if 'command' in server else 'http'),
                                                 'configuration_names': sorted(server.get('env', {}).keys()),
                                                 'source': origin(path), 'status': 'configured; health not inferred'})
            except (ValueError, TypeError) as exc:
                result['errors'].append(f'{filename}: {type(exc).__name__}')
    for path in sorted(base.rglob('*.py')):
        relative = path.relative_to(base)
        if any(part in IGNORE or part.startswith('test') for part in relative.parts):
            continue
        try:
            surface = python_surface(path)
        except (SyntaxError, UnicodeError) as exc:
            result['errors'].append(f'{relative.as_posix()}: {type(exc).__name__}'); continue
        result['mcp_tools'].extend(surface.pop('tools'))
        if surface['flags'] or surface['entry_point'] or relative.parts[0] in {'tools', 'scripts', 'hooks'}:
            surface.update(name=relative.as_posix(), classification='CLI candidate' if surface['flags'] else 'helper or hook; not established as a human command',
                           invocation=f'python "{path.as_posix()}" --help' if surface['flags'] else None,
                           status='source inspected; execute only when the documented owning runtime permits')
            result['scripts'].append(surface)
    for path in sorted(base.rglob('*.cmd')):
        if not any(part in IGNORE for part in path.relative_to(base).parts):
            result['cli_entries'].append({'name': path.name, 'invocation': f'& "{path.as_posix()}" --help', 'source': origin(path),
                                          'status': 'launcher present; help/runtime proof is recorded separately'})
    for path in sorted(base.rglob('pyproject.toml')):
        if any(part in IGNORE for part in path.relative_to(base).parts):
            continue
        try:
            config = tomllib.loads(path.read_text(encoding='utf-8'))
            for name, target in config.get('project', {}).get('scripts', {}).items():
                result['cli_entries'].append({'name': name, 'target': target, 'invocation': f'{name} --help',
                                              'source': origin(path), 'status': 'entry point declared; installation/PATH not inferred'})
        except ValueError as exc:
            result['errors'].append(f'{path.name}: {type(exc).__name__}')
    return result


def live_inventory(root: Path) -> dict:
    """Read existing gateway and ContextForge registries using the toolbox adapter.

    Input: marketplace root. Output: allowlisted public metadata and explicit failures.
    Side effects: authenticated GETs only; credential values never reach the inventory.
    Choose instead of duplicating credential handling or inventing another tool registry.
    """
    path = root / 'plugins/propria-toolbox/scripts/generate_catalog.py'
    spec = importlib.util.spec_from_file_location('existing_toolbox_catalog', path)
    adapter = importlib.util.module_from_spec(spec); spec.loader.exec_module(adapter)
    result = {'source': origin(path), 'checked_at': datetime.now(timezone.utc).isoformat(), 'gateway_tools': [], 'servers': [], 'contextforge_tools': [], 'errors': []}
    try:
        values = adapter.fetch_gateway()
        fields = {'id', 'name', 'description', 'capability', 'formats', 'side_effect', 'execution_policy', 'input_schema', 'inputSchema', 'output_schema', 'outputSchema', 'version', 'provenance', 'tool_version', 'contract_version', 'input_schema_version', 'output_schema_version', 'quality'}
        result['gateway_tools'] = [{k: v for k, v in item.items() if k in fields} for item in values]
    except (Exception, SystemExit) as exc:
        result['errors'].append(f'tool gateway GET /tools failed: {type(exc).__name__}')
    try:
        token = adapter.cf_token()
        servers = adapter.cf_get('/servers?include_inactive=true', token)
        tools = adapter.cf_get('/tools?include_inactive=true&limit=0', token)
        server_fields = {'id', 'name', 'description', 'associatedTools', 'isActive', 'enabled'}
        tool_fields = {'id', 'name', 'description', 'inputSchema', 'input_schema', 'outputSchema', 'annotations', 'enabled', 'gatewayId', 'gateway_id', 'originalName', 'original_name'}
        result['servers'] = [{k: v for k, v in item.items() if k in server_fields} for item in servers]
        result['contextforge_tools'] = [{k: v for k, v in item.items() if k in tool_fields} for item in tools]
    except (Exception, SystemExit) as exc:
        result['errors'].append(f'ContextForge registry GET failed: {type(exc).__name__}')
    return result


def write_plugin_page(output: Path, plugin: dict) -> None:
    """Write one complete plugin reference from extracted source descriptions.

    Inputs: output folder, plugin inventory. Output: Markdown page.
    Side effects: documentation file write only. Choose for readable per-plugin detail.
    """
    body = [plugin['description'], '', f"Source: `{plugin['source_root']}`. Version: `{plugin['version']}`.",
            f"Registered: `{plugin['registered']}`. Installed manifests: {', '.join(plugin['installed_in']) or 'not found in inspected manifests'}.",
            '', '## How to invoke it', '',
            'Slash commands run inside an agent app. Terminal commands run in PowerShell. MCP tools require an attached server and are called by the agent or an MCP client. A skill is an instruction package, not a standalone executable.',
            '', 'Descriptions below are extracted from source metadata/docstrings. This is discovery evidence, not a claim every service invocation passed.', '']
    for kind in ('commands', 'skills', 'agents', 'cli_entries', 'scripts', 'mcp_tools', 'mcp_servers'):
        body.extend([f"## {kind.replace('_', ' ').title()}", ''])
        if not plugin[kind]:
            body.extend(['No entries found in the inspected declarations.', '']); continue
        for item in plugin[kind]:
            body.extend([f"### `{item['name']}`", '', str(item.get('description') or item.get('classification') or item.get('transport') or ''), ''])
            if item.get('invocation'):
                body.extend(['```text', item['invocation'], '```', ''])
            if item.get('argument_hint'):
                body.extend([f"Arguments: `{item['argument_hint']}`", ''])
            if item.get('flags'):
                body.extend(['Declared arguments: ' + ', '.join(f'`{f}`' for f in item['flags']), ''])
            if item.get('subcommands'):
                body.extend(['Declared subcommands:', '', '| Command | Source help |', '|---|---|'] +
                            [f"| `{s['name']}` | {cell(s.get('help') or s.get('description'))} |" for s in item['subcommands']] + [''])
            if item.get('arguments'):
                body.extend(['Argument contracts (subcommand ownership follows the cited parser; not every flag belongs to every command):', '',
                             '| Argument | Type/action | Required | Choices | Meaning |', '|---|---|---|---|---|'] +
                            [f"| {cell(', '.join(a['names']))} | {cell(a.get('type') or a.get('action'))} | {cell(a.get('required', 'positional' if a['names'] and not a['names'][0].startswith('-') else False))} | {cell(a.get('choices'))} | {cell(a.get('help'))} |" for a in item['arguments']] + [''])
            if item.get('parameters'):
                body.extend(['| Parameter | Declared type |', '|---|---|'] + [f"| `{p['name']}` | {cell(p['type'])} |" for p in item['parameters']] + [''])
            if item.get('status'):
                body.extend([f"Validation: {item['status']}.", ''])
            body.extend([f"Source: {citation(item['source'])}", ''])
    if plugin['errors']:
        body.extend(['## Incomplete checks', ''] + [f'- {e}' for e in plugin['errors']])
    if plugin.get('federated_tools'):
        body.extend(['', '## Existing hosted MCP exposure', '',
                     'The live ContextForge server associated with this plugin exposes the following names. Complete argument schemas and descriptions are in [[Code/wiki/contextforge-tools]]. This is registry discovery, not invocation proof.', ''] +
                    [f"- `{name}`" for name in plugin['federated_tools']])
    body.extend(['', 'Back to [[Code/wiki/plugin-inventory|Plugin inventory]].'])
    (output / 'plugins' / f"{plugin['name']}.md").write_text(note(plugin['name'], '\n'.join(body)), encoding='utf-8')


def registry_pages(output: Path, registry: dict) -> None:
    """Render live tool arguments and effects without invoking any registered tool.

    Inputs: wiki output and sanitized registry. Outputs: registry Markdown pages.
    Side effects: documentation writes. Choose for service tools beyond plugin-local code.
    """
    server_body = ['These are existing virtual servers returned by ContextForge. Attach the required server in your MCP client; its tool names are listed below. Enabled registration does not prove every upstream call works.', '']
    for server in registry['servers']:
        server_body.extend([f"## `{server['name']}`", '', str(server.get('description', '')), '', f"Server ID: `{server.get('id')}`. Enabled: `{server.get('enabled')}`.", '',
                            *[f"- `{name}`" for name in server.get('associatedTools', [])], ''])
    (output / 'mcp-servers.md').write_text(note('MCP servers and exposed tools', '\n'.join(server_body)), encoding='utf-8')
    for category, key in [('atomic-tools', 'gateway_tools'), ('contextforge-tools', 'contextforge_tools')]:
        values = registry[key]
        body = [f"Read from the existing registry at `{registry['checked_at']}`. {len(values)} entries.", '',
                'Registry presence is not a successful tool invocation. Preserve the declared side effects and execution policy when selecting a tool.', '',
                'Gateway tools are callable through the attached `atomic-tools` MCP server or its documented authenticated HTTP run endpoint. ContextForge tools are callable by an MCP client attached to a virtual server that exposes the named tool.', '',
                'Use the exact tool name and supply the required fields shown in its schema. A placeholder is not a valid real source or workflow ID.', '']
        if category == 'atomic-tools':
            body.extend(['## Browse before executing', '',
                         'ContextForge exposes one directory tool, `atomic-tools-atomic-tools`, over the catalog. Read-only examples:', '',
                         '```json', '{"path":""}', '{"path":"messages"}', '{"path":"messages.sms-xml"}', '```', '',
                         'To execute, add `run` containing the source locator and tool options, matching the contract returned by the browse call:', '',
                         '```json', '{"path":"messages.sms-xml","run":{"source_ref":"b2://salem-data/<actual-object-key>","args":{}}}', '```', '',
                         'This last example is a payload template, not an executed job. A real locator and the tool-specific options must be supplied. The gateway HTTP equivalent is authenticated `POST /tools/{id}/run` with `{source_ref,args}`.', '',
                         'The ContextForge atomic-tool description still reports 43 tools, while the directly read gateway reports 55. This is an observed description-freshness gap; the live gateway inventory is the source for the 55 listed IDs.', ''])
        for item in values:
            name = item.get('name') or item.get('id')
            body.extend([f'## `{name}`', '', str(item.get('description') or 'Description missing from registry.'), ''])
            for field in ('id', 'capability', 'formats', 'side_effect', 'execution_policy', 'enabled'):
                if field in item:
                    body.extend([f"{field}: `{item[field]}`", ''])
            if category == 'contextforge-tools':
                names = [s['name'] for s in registry['servers'] if name in s.get('associatedTools', [])]
                body.extend([f"Exposed by: {', '.join('`'+n+'`' for n in names) or 'no virtual-server association returned'}; see [[Code/wiki/mcp-servers]].", ''])
            schema = item.get('inputSchema') or item.get('input_schema')
            if schema:
                body.extend(['Input contract:', '', '```json', json.dumps(schema, ensure_ascii=False, indent=2), '```', ''])
            else:
                body.extend(['Input schema was not returned by this registry. Discover the tool schema through MCP before calling it; no arguments are invented here.', ''])
            body.extend([f"Source: `assets/tool-inventory.json` → `live_registry.{key}` → `{name}`; registry adapter {citation(registry['source'])}.", ''])
        body.extend(['Back to [[Code/wiki/plugin-inventory|Plugin inventory]].'])
        (output / f'{category}.md').write_text(note(category, '\n'.join(body)), encoding='utf-8')


def main() -> None:
    """Generate a source-backed wiki inventory with optional live registry discovery.

    Inputs: CLI marketplace/output/live flags. Outputs: notes, CSV, JSON, SHA-256 manifest.
    Side effects: writes the named output only; no tool execution or catalog mutations.
    Choose as the reproducible refresh entry point for this documentation inventory.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--marketplace', type=Path, default=Path('E:/AI_Workspace/plugins'))
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--consignatio-root', type=Path, default=PROJECT_ROOT,
                        help='Propria root; discovery is limited to the two declared Consignatio source roots.')
    parser.add_argument('--inventory-only', action='store_true',
                        help='Write only plugin-inventory.md, assets/tool-inventory.json and assets/human-commands.csv.')
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--docstore-schemas', type=Path, help='Recorded read-only docstore_capabilities discovery JSON.')
    args = parser.parse_args(); output = args.output.resolve(); output.mkdir(parents=True, exist_ok=True)
    (output / 'assets').mkdir(exist_ok=True); (output / 'plugins').mkdir(exist_ok=True)
    marketplace_path = args.marketplace / '.claude-plugin/marketplace.json'
    registered = json.loads(marketplace_path.read_text(encoding='utf-8'))['plugins']
    known = {item['name'] for item in registered}
    for path in sorted((args.marketplace / 'plugins').glob('*/.claude-plugin/plugin.json')):
        if any(part in IGNORE for part in path.relative_to(args.marketplace).parts):
            continue
        meta = json.loads(path.read_text(encoding='utf-8-sig'))
        if meta['name'] not in known:
            registered.append({**meta, 'source': path.parent.parent.relative_to(args.marketplace).as_posix(), 'registered': False})
    installed = {}
    for app in ('.claude', '.codex'):
        path = Path.home() / app / 'plugins/installed_plugins.json'
        if path.exists():
            installed[app] = {name.split('@')[0] for name in json.loads(path.read_text(encoding='utf-8')).get('plugins', {})}
    plugins = [plugin_inventory(args.marketplace, item, installed) for item in sorted(registered, key=lambda p: p['name'])]
    consignatio = consignatio_inventory(args.consignatio_root)
    registry = live_inventory(args.marketplace) if args.live else {'checked_at': None, 'gateway_tools': [], 'servers': [], 'contextforge_tools': [], 'errors': ['Live registry lookup not requested.']}
    for plugin in plugins:
        server_name = 'atomic-tools' if plugin['name'] == 'propria-toolbox' else plugin['name']
        plugin['federated_tools'] = sorted({name for server in registry['servers'] if server['name'] == server_name
                                            for name in server.get('associatedTools', [])})
    inventory = {'generated_at': datetime.now(timezone.utc).isoformat(), 'owner_date': DATE, 'byline': BYLINE,
                 'scope': 'registered Propria marketplace, additional direct plugin manifests, bounded Consignatio Python source roots, local exposed declarations and optional existing live registries; excludes retired copies and third-party cache trees',
                 'marketplace_source': origin(marketplace_path), 'plugins': plugins,
                 'consignatio': consignatio, 'live_registry': registry}
    if args.docstore_schemas:
        discovered = json.loads(args.docstore_schemas.read_text(encoding='utf-8'))
        inventory['docstore_operations'] = discovered
        operations_body = ['Docstore exposes five MCP entry points and discovers the following operations through `docstore_capabilities`.', '',
                           'Read each operation schema before calling it. Invoke with `docstore_query`, supplying `operation`, `arguments`, and `mode`. Read mode rejects mutations; write mode retains governance checks.', '',
                           '```json', '{"operation":"docstore_revision_state","arguments":{"document_key":"document:casebible_catalog_guide_20261004"},"mode":"read"}', '```', '',
                           f"Discovery evidence: {citation(origin(args.docstore_schemas))}", '']
        for operation in discovered['operations']:
            operations_body.extend([f"## `{operation['operation']}`", '', operation.get('description', ''), '',
                                    f"Read only: `{operation.get('read_only')}`. Capability group: `{operation.get('group')}`.", '',
                                    '```json', json.dumps(operation.get('input_schema', {}), ensure_ascii=False, indent=2), '```', ''])
        if not args.inventory_only:
            (output / 'docstore-operations.md').write_text(note('Docstore operations', '\n'.join(operations_body)), encoding='utf-8')
    (output / 'assets/tool-inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding='utf-8')
    rows = []
    if not args.inventory_only:
        for plugin in plugins:
            write_plugin_page(output, plugin)
    for plugin in plugins:
        for kind in ('commands', 'cli_entries', 'scripts'):
            for item in plugin[kind]:
                if item.get('invocation'):
                    rows.append({'plugin': plugin['name'], 'kind': kind, 'name': item['name'], 'invocation': item['invocation'],
                                 'description': item.get('description') or item.get('status', ''), 'source': item['source']['path'],
                                 'line': item['source']['line'], 'sha256': item['source']['sha256'], 'validation': item.get('status') or 'slash-command source declaration',
                                 'generated_by': BYLINE, 'owner_date': DATE})
    for item in consignatio['human_commands']:
        rows.append({'plugin': 'Consignatio', 'kind': 'python_cli', 'name': item['name'], 'invocation': item['invocation'],
                     'description': item['summary'], 'source': item['source']['path'], 'line': item['source']['line'],
                     'sha256': item['source']['sha256'], 'validation': 'AST declaration; command not executed',
                     'generated_by': BYLINE, 'owner_date': DATE})
    with (output / 'assets/human-commands.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['plugin', 'kind', 'name', 'invocation', 'description', 'source', 'line', 'sha256', 'validation', 'generated_by', 'owner_date'])
        writer.writeheader(); writer.writerows(rows)
    if registry.get('source') and not args.inventory_only:
        registry_pages(output, registry)
    totals = {kind: sum(len(p[kind]) for p in plugins) for kind in ('skills', 'commands', 'agents', 'mcp_tools', 'scripts', 'cli_entries')}
    consignatio_counts = {kind: len(consignatio[kind]) for kind in
                          ('mcp_tools', 'temporal_activities', 'temporal_workflows', 'human_commands', 'unresolved_declarations')}
    body = [f"{len(plugins)} plugin sources inspected: {sum(p['registered'] for p in plugins)} marketplace registrations and {sum(not p['registered'] for p in plugins)} additional direct manifests.", '',
            '## Choose an entry point', '',
            '- [[Code/wiki/case-bible-search|Search Case Bible content]]',
            '- [[Code/wiki/search-and-recall|Terminal commands for code search and memory recall]]',
            '- [[Code/wiki/atomic-tools|Atomic tools from the existing gateway]]',
            '- [[Code/wiki/contextforge-tools|Tools exposed through ContextForge]]', '',
            '- [[Code/wiki/mcp-servers|Virtual servers and tool associations]]',
            '- [[Code/wiki/docstore-operations|Docstore operation schemas]]', '',
            f"Declared surfaces: {totals['skills']} skills, {totals['commands']} slash commands, {totals['agents']} agents, {totals['mcp_tools']} local MCP declarations, {totals['scripts']} Python helpers/CLI candidates and {totals['cli_entries']} launcher/entry-point declarations.", '',
            f"Live registries returned {len(registry['gateway_tools'])} gateway tools, {len(registry['servers'])} virtual servers and {len(registry['contextforge_tools'])} ContextForge tools. These counts overlap local declarations and must not be added into a unique-tool total.", '',
            '## Consignatio source declarations', '',
            f"The bounded Consignatio source scan found {consignatio_counts['mcp_tools']} MCP tools, "
             f"{consignatio_counts['temporal_activities']} Temporal Activities, {consignatio_counts['temporal_workflows']} Temporal Workflows, "
             f"{consignatio_counts['human_commands']} Python human-callable CLI candidates, and "
             f"{consignatio_counts['unresolved_declarations']} unresolved Temporal names. Full docstring contracts, signatures, source lines and file hashes are in `assets/tool-inventory.json`; CLI candidates are also in `assets/human-commands.csv`.", '',
            'Scanned only `modules/Consignatio/casebible/tools` and `modules/Consignatio/Intake/backend/src/casebible_index`; declarations are discovered statically and are not execution or deployment proof.', '',
            '| Plugin | Version | Skills | Slash commands | MCP declarations | CLI entries |', '|---|---|---:|---:|---:|---:|']
    for p in plugins:
        body.append(f"| [[Code/wiki/plugins/{p['name']}\\|{p['name']}]] | {cell(p['version'])} | {len(p['skills'])} | {len(p['commands'])} | {len(p['mcp_tools'])} | {len(p['cli_entries'])} |")
    body.extend(['', '## Complete machine-readable inventory', '',
                 '[Tool inventory JSON](assets/tool-inventory.json) contains full descriptions, parameters and source identities. [Human commands CSV](assets/human-commands.csv) is filterable by plugin and command type.', '',
                 '## Refresh and validation', '',
                 'Generated descriptions come from source docstrings/metadata or existing registries. Update those sources first, then regenerate. Missing docstrings and absent input contracts remain explicit findings.', '',
                 f'Source generator: {citation(origin(Path(__file__).resolve()))}', '',
                 '```powershell', f'python "{Path(__file__).resolve().as_posix()}" --output "<wiki-output-folder>" --live', '```', '',
                 'This is a bounded documentation inventory, not a new operational catalog or index. Source inspection does not validate credentials, live service health, semantic relevance or every mutation command. The search guide records the commands tested read-only.', '',
                 f'Marketplace evidence: {citation(inventory["marketplace_source"])}'])
    if registry['errors']:
        body.extend(['', '## Incomplete registry checks', ''] + [f'- {e}' for e in registry['errors']])
    (output / 'plugin-inventory.md').write_text(note('Custom plugins and tools', '\n'.join(body)), encoding='utf-8')
    print(json.dumps({'plugins': len(plugins), **totals, 'human_command_rows': len(rows), 'gateway_tools': len(registry['gateway_tools']),
                      'contextforge_tools': len(registry['contextforge_tools']), 'errors': registry['errors']}))


if __name__ == '__main__':
    main()

"""The Rust reader of the state-machine hooks: ``read_rust(path, source)``.

Built on a tree-sitter syntax tree. Every ``struct`` with a status field or a
lifecycle flag becomes one ``Machine``; ``enum`` items give the states. A
``self`` receiver resolves to the ``impl`` type; any other receiver resolves
through parameter and ``let`` types and counts only against that type.
``loose_sites`` hands those to the hook for the types of other files; a
receiver that does not resolve is reported once as ``<unresolved>``. ``#[cfg(test)]`` modules,
``tests/`` and ``target/`` are skipped. A parse error cannot run (exit 2).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from functools import lru_cache
from pathlib import PurePosixPath

import tree_sitter_rust
from tree_sitter import Language, Node, Parser, Tree

from pipelines_hooks.code.state_machine_model import (
    LIFECYCLE_TIMESTAMPS,
    STATUS_FIELDS,
    Edge,
    Machine,
    Site,
    Use,
    attach,
)
from pipelines_hooks.core.errors import CannotRun

TABLE_NAMES = frozenset({"LEGAL", "TRANSITIONS", "EDGES"})
FUNCTION_NAMES = frozenset({"transition", "apply", "step"})
STRING_TYPES = re.compile(r"^(&('\w+\s+)?str|String|str|[iu](8|16|32|64|128|size))$")
ENUM_SUFFIXES = ("Status", "State", "Phase", "Stage", "Lifecycle")
_OPTION = re.compile(r"^Option<(.*)>$")
_REFUSAL = re.compile(r"Result<.*,\s*(?:[\w:]+::)?(\w+Refused)\s*>")
_STATUS_WORD = re.compile(rb"\b(?:" + "|".join(STATUS_FIELDS).encode() + rb")\b")
_PARSER = Parser(Language(tree_sitter_rust.language()))


def _text(node: Node | None) -> str:
    return node.text.decode("utf-8", "replace") if node is not None and node.text is not None else ""


def _skipped(path: str) -> bool:
    return bool({"tests", "target"} & set(PurePosixPath(path).parts[:-1]))


#: ``#[cfg(..)] field,`` inside a struct pattern or definition (the grammar takes no attribute there).
_FIELD_ATTRIBUTE = re.compile(rb"#\[[^\]]*\](?=\s*(?:ref\s+|mut\s+)?\w+\s*[,}:])")
#: ``&_`` or ``&mut _`` as a fn-pointer parameter type (the grammar reads it as a pattern).
_REFERENCE_HOLE = re.compile(rb"(&\s*(?:mut\s+)?)_(?=\s*[,)>])")


def _normalise(data: bytes) -> bytes:
    """``data`` with field attributes blanked and ``&_`` named, byte for byte the same length."""
    blanked = _FIELD_ATTRIBUTE.sub(lambda m: re.sub(rb"[^\n]", b" ", m.group(0)), data)
    return _REFERENCE_HOLE.sub(rb"\1X", blanked)


@lru_cache(maxsize=2)
def _tree(data: bytes) -> tuple[Tree, bytes]:
    """The tree of ``data`` and the buffer its nodes point into, kept together.

    The hook reads one file through five readers in a row; the last files stay
    parsed so that a file is parsed once, not once per reader.
    """
    tree = _PARSER.parse(data)
    if tree.root_node.has_error:
        # Retry once with same-length rewrites of the constructs the grammar lacks.
        # Offsets, and so line numbers, are unchanged; a file that still fails is not read.
        data = _normalise(data)
        tree = _PARSER.parse(data)
    return tree, data


def parse(path: str, data: bytes, *, strict: bool = True) -> Tree:
    """The syntax tree of ``data``; a parse error cannot run unless ``strict`` is off.

    With ``strict`` off the error-recovered tree is read as it is: the grammar
    lags the compiler (``_normalise`` covers the known gaps), and a
    file outside the change must not stop the census.

    ``Node.text`` reads the parsed buffer without owning it, so the caller holds
    ``data`` (and the tree) for as long as it reads nodes; a temporary buffer is
    freed under the nodes and a large file segfaults.
    """
    tree, _ = _tree(data)
    if strict and tree.root_node.has_error:
        raise CannotRun(f"{path}: Rust source does not parse")
    return tree


def _items(node: Node) -> Iterator[Node]:
    """Every item below ``node`` except the bodies of ``#[cfg(test)]`` modules."""
    cfg_test = False
    for child in node.named_children:
        if child.type == "attribute_item":
            cfg_test = cfg_test or "cfg(test)" in _text(child).replace(" ", "")
            continue
        if child.type == "mod_item" and cfg_test:
            cfg_test = False
            continue
        cfg_test = False
        yield child
        body = child.child_by_field_name("body")
        if child.type in {"mod_item", "impl_item"} and body is not None:
            yield from _items(body)


def read_rust(path: str, source: str, *, strict: bool = True) -> list[Machine]:
    """One ``Machine`` per struct with a status field or lifecycle flag."""
    if _skipped(path):
        return []
    data = source.encode("utf-8")
    tree = parse(path, data, strict=strict)
    items = list(_items(tree.root_node))
    enums = {
        _text(i.child_by_field_name("name")): tuple(
            _text(v.child_by_field_name("name"))
            for v in i.named_children[-1].named_children
            if v.type == "enum_variant"
        )
        for i in items
        if i.type == "enum_item"
    }
    consts = {
        _text(i.child_by_field_name("name")): i.child_by_field_name("value")
        for i in items
        if i.type in {"const_item", "static_item"}
    }
    function = _transition(items)
    machines = [m for i in items if i.type == "struct_item" for m in [_machine(path, i, enums, consts, function)] if m]
    for use in _file_uses(path, data):
        for machine in machines:
            if use.field == machine.status_field and use.receiver == machine.type_name:
                attach(machine, use)
    return machines


def enum_declarations(path: str, source: str, *, strict: bool = True) -> dict[str, Machine]:
    """Enum name -> a declaration-only ``Machine`` for each enum of this file that owns a machine.

    The enum owns one when an ``impl`` of it has the transition function, or the
    file has a ``LEGAL``/``TRANSITIONS``/``EDGES`` table beside it. The hook
    copies the declaration onto every type, in any file, that holds the enum as
    its status.
    """
    if _skipped(path):
        return {}
    tree = parse(path, source.encode("utf-8"), strict=strict)
    items = list(_items(tree.root_node))
    enums = {
        _text(i.child_by_field_name("name")): tuple(
            _text(v.child_by_field_name("name"))
            for v in i.named_children[-1].named_children
            if v.type == "enum_variant"
        )
        for i in items
        if i.type == "enum_item"
    }
    consts = {
        _text(i.child_by_field_name("name")): i.child_by_field_name("value")
        for i in items
        if i.type in {"const_item", "static_item"}
    }
    function = _transition(items)
    found: dict[str, Machine] = {}
    for name in enums:
        machine = Machine("rust", path, 0, name, status_field="", status_type=name, status_kind="enum")
        _declare(machine, consts, function.get(name), enums)
        if machine.declared:
            found[name] = machine
    for machine in _definition_statics(path, items):
        found.setdefault(machine.type_name, machine)
    return found


def enum_names(path: str, source: str, *, strict: bool = True) -> frozenset[str]:
    """The ``enum`` items of a file: the types that may be a state type."""
    if _skipped(path):
        return frozenset()
    tree = parse(path, source.encode("utf-8"), strict=strict)
    return frozenset(_text(i.child_by_field_name("name")) for i in _items(tree.root_node) if i.type == "enum_item")


def definition_refusals(path: str, source: str, *, strict: bool = True) -> dict[str, tuple[str, str]]:
    """Machine-definition type -> (transition function, the error it returns).

    A machine-definition type is a struct with the fields ``initial`` and ``edges``; its
    transition function takes a reference to one and returns ``Result<_, E>``. ``E`` is the
    refusal, whatever it is called.
    """
    if _skipped(path):
        return {}
    items = list(_items(parse(path, source.encode("utf-8"), strict=strict).root_node))
    types = {name for name, fields in _struct_field_names(items).items() if {"initial", "edges"} <= fields}
    found: dict[str, tuple[str, str]] = {}
    for item in (i for i in items if i.type == "function_item"):
        result = re.search(
            r"Result<.*,\s*(?:[\w:]+::)?(\w+)\s*>\s*$", _text(item.child_by_field_name("return_type")), re.S
        )
        params = item.child_by_field_name("parameters")
        for param in params.named_children if params is not None else []:
            kind = _bare_type(_text(param.child_by_field_name("type")), "") if param.type == "parameter" else None
            if result and kind in types:
                found.setdefault(kind, (_text(item.child_by_field_name("name")), result.group(1)))
    return found


def _struct_field_names(items: list[Node]) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for item in (i for i in items if i.type == "struct_item"):
        body = item.child_by_field_name("body")
        found[_text(item.child_by_field_name("name"))] = {
            _text(f.child_by_field_name("name"))
            for f in (body.named_children if body is not None else [])
            if f.type == "field_declaration"
        }
    return found


def _initialisers(node: Node | None) -> dict[str, Node]:
    """Field name -> value of a struct expression."""
    body = node.child_by_field_name("body") if node is not None else None
    found: dict[str, Node] = {}
    for c in body.named_children if body is not None else []:
        value = c.child_by_field_name("value") if c.type == "field_initializer" else None
        if value is not None:
            found[_text(c.child_by_field_name("field"))] = value
    return found


def _definition_statics(path: str, items: list[Node]) -> list[Machine]:
    """A ``const`` or ``static`` that is a machine definition: a struct literal with ``initial`` and ``edges``."""
    found: list[Machine] = []
    for item in (i for i in items if i.type in {"const_item", "static_item"}):
        value = item.child_by_field_name("value")
        fields = _initialisers(value) if value is not None and value.type == "struct_expression" else {}
        if "initial" not in fields or "edges" not in fields:
            continue
        generic = re.match(r"\s*[\w:]+\s*<\s*([\w:]+)", _text(item.child_by_field_name("type")))
        state = generic.group(1).split("::")[-1] if generic else _text(fields["initial"]).split("::")[0]
        machine = Machine("rust", path, item.start_point.row + 1, state, status_field="", status_type=state)
        machine.status_kind = "enum"
        machine.table = _text(item.child_by_field_name("name"))
        machine.def_type = _text(value.child_by_field_name("name")).split("::")[-1] if value is not None else None
        machine.edges = _definition_edges(fields["edges"])
        machine.initial = _token(fields["initial"])
        machine.terminals = tuple(_token(n) for n in _elements(fields.get("terminals")))
        machine.states = tuple(_token(n) for n in _elements(fields.get("states"))) if machine.edges else ()
        found.append(machine)
    return found


def _definition_edges(value: Node | None) -> tuple[Edge, ...]:
    """One edge per entry of ``&[..]``: a struct literal ``Edge { from, event, to, .. }`` or a call ``edge(id, from, event, .., to)``.

    A call is read by its scoped-path arguments (``State::Open``): the first is the source,
    the second the event, the last the target; a guard that is not a scoped path is skipped.
    """
    edges = []
    for element in _elements(value):
        if element.type == "struct_expression":
            fields = _initialisers(element)
            if {"from", "event", "to"} <= set(fields):
                edges.append((_token(fields["from"]), _token(fields["event"]), _token(fields["to"])))
        elif element.type == "call_expression":
            arguments = element.child_by_field_name("arguments")
            paths = [
                a for a in (arguments.named_children if arguments is not None else []) if a.type == "scoped_identifier"
            ]
            if len(paths) >= 3:
                edges.append((_token(paths[0]), _token(paths[1]), _token(paths[-1])))
    return tuple(edges)


def loose_sites(path: str, source: str, *, strict: bool = True) -> list[Use]:
    """The uses whose receiver is not ``self``: the hook matches them by resolved type, crate-wide."""
    if _skipped(path):
        return []
    data = source.encode("utf-8")
    parse(path, data, strict=strict)
    return [use for use in _file_uses(path, data) if not use.local]


@lru_cache(maxsize=1)
def _file_uses(path: str, data: bytes) -> tuple[Use, ...]:
    """Every use in one file, computed once for the two readers that split it by receiver."""
    if not _STATUS_WORD.search(data):
        return ()
    tree, _ = _tree(data)
    return tuple(_uses(path, list(_items(tree.root_node)), frozenset(re.findall(r"\w+", data.decode("utf-8")))))


def _kind(type_text: str, enums: dict[str, tuple[str, ...]]) -> tuple[str, str, bool]:
    """``(type, kind, nullable)`` of a field type."""
    match = _OPTION.match(type_text)
    inner = match.group(1).strip() if match else type_text
    name = inner.split("::")[-1]
    if STRING_TYPES.match(inner):
        return inner, "string", bool(match)
    return name, ("enum" if name in enums or name.endswith(ENUM_SUFFIXES) else ""), bool(match)


def _machine(
    path: str,
    item: Node,
    enums: dict[str, tuple[str, ...]],
    consts: dict[str, Node | None],
    function: dict[str, tuple[str, str]],
) -> Machine | None:
    body = item.child_by_field_name("body")
    fields = [
        (_text(f.child_by_field_name("name")), _text(f.child_by_field_name("type")))
        for f in (body.named_children if body is not None else [])
        if f.type == "field_declaration"
    ]
    flags = tuple(
        name
        for name, type_text in fields
        if name.startswith("is_")
        or name.endswith("_requested")
        or name == "terminal"
        or (name in LIFECYCLE_TIMESTAMPS and _kind(type_text, enums)[2])
    )
    status = next(((n, t) for n, t in fields if n in STATUS_FIELDS), None)
    if status is None and not flags:
        return None
    name = _text(item.child_by_field_name("name"))
    machine = Machine("rust", path, item.start_point.row + 1, name, flags=flags)
    if status is not None:
        machine.status_field = status[0]
        machine.status_type, machine.status_kind, _ = _kind(status[1], enums)
        machine.guessed_enum = machine.status_kind == "enum" and machine.status_type not in enums
        _declare(machine, consts, function.get(name), enums)
    return machine


def _declare(
    machine: Machine,
    consts: dict[str, Node | None],
    function: tuple[str, str] | None,
    enums: dict[str, tuple[str, ...]],
) -> None:
    table: str | None = next((n for n in ("TRANSITIONS", "LEGAL", "EDGES") if n in consts), None)
    if table is None:
        table = _edge_table_of(consts, enums, machine.status_type)
    if table is not None:
        machine.table, machine.edges = table, _edges(consts[table])
    if function is not None:
        machine.function, machine.refusal = function
    initial = consts.get("INITIAL")
    machine.initial = _token(initial) if initial is not None else None
    terminal = consts.get("TERMINALS", consts.get("TERMINAL"))
    machine.terminals = tuple(_token(n) for n in _elements(terminal)) if terminal is not None else ()
    machine.states = enums.get(machine.status_type or "", ())


def _edge_table_of(consts: dict[str, Node | None], enums: dict[str, tuple[str, ...]], state: str | None) -> str | None:
    """A ``const`` or ``static`` under any name whose value is an array of ``(from, to)`` or
    ``(from, event, to)`` tuples over the enum ``state``: ``Enum::Variant`` paths in the source slot."""
    for name, value in consts.items():
        elements = _elements(value)
        if not elements or not all(e.type == "tuple_expression" and len(e.named_children) in {2, 3} for e in elements):
            continue
        sources = {_text(e.named_children[0]).partition("::")[0] for e in elements}
        if sources == {state} and state in enums and _edges(value):
            return name
    return None


def _elements(node: Node | None) -> list[Node]:
    while node is not None and node.type == "reference_expression":
        node = node.child_by_field_name("value")
    if node is None:
        return []
    return list(node.named_children) if node.type in {"array_expression", "tuple_expression"} else [node]


def _token(node: Node) -> str:
    """``State::Done`` -> ``Done``; ``"start"`` -> ``start``."""
    if node.type == "string_literal":
        return _text(node)[1:-1]
    return _text(node).split("::")[-1]


def _edges(value: Node | None) -> tuple[Edge, ...]:
    edges: list[Edge] = []
    for element in _elements(value):
        parts = [_token(p) for p in element.named_children] if element.type == "tuple_expression" else []
        if len(parts) == 3:
            edges.append((parts[0], parts[1], parts[2]))
        elif len(parts) == 2:
            edges.append((parts[0], parts[1], parts[1]))
    return tuple(edges)


def _transition(items: list[Node]) -> dict[str, tuple[str, str]]:
    """impl type -> (``Type.fn``, refusal) for ``transition``/``apply``/``step`` returning ``Result<_, *Refused>``."""
    found: dict[str, tuple[str, str]] = {}
    for item in (i for i in items if i.type == "function_item" and i.parent is not None):
        owner = _impl_type(item)
        name = _text(item.child_by_field_name("name"))
        match = _REFUSAL.search(_text(item.child_by_field_name("return_type")))
        if owner and name in FUNCTION_NAMES and match:
            found.setdefault(owner, (f"{owner}.{name}", match.group(1)))
    return found


def _impl_type(node: Node) -> str:
    parent = node.parent
    while parent is not None and parent.type != "impl_item":
        parent = parent.parent
    return _text(parent.child_by_field_name("type")).split("<")[0] if parent is not None else ""


_WRAPPERS = frozenset({"Option", "Box", "Arc", "Rc", "Cell", "RefCell", "Mutex", "RwLock", "MutexGuard"})
_LEADING = re.compile(r"^(?:&\s*(?:'\w+\s+)?|mut\s+|dyn\s+|\*\s*|\(\s*)+")


def _bare_type(text: str, owner: str) -> str | None:
    """The one type a Rust type text names: references, ``Option``, ``Box`` and ``Arc`` peeled."""
    text = text.strip()
    while True:
        text = _LEADING.sub("", text).rstrip(") ")
        head, _, rest = text.partition("<")
        if head.split("::")[-1] in _WRAPPERS and rest.endswith(">"):
            text = rest[:-1]
            continue
        break
    name = head.split("::")[-1].strip()
    if name == "Self":
        return owner or None
    return name if name[:1].isalpha() else None


def _struct_fields(items: list[Node]) -> dict[str, dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    for item in (i for i in items if i.type == "struct_item"):
        body = item.child_by_field_name("body")
        name = _text(item.child_by_field_name("name"))
        found[name] = {
            _text(f.child_by_field_name("name")): kind
            for f in (body.named_children if body is not None else [])
            if f.type == "field_declaration"
            for kind in [_bare_type(_text(f.child_by_field_name("type")), name)]
            if kind
        }
    return found


def _value_type(node: Node | None, scope: dict[str, str | None], owner: str) -> str | None:
    """The type of a ``let`` initialiser: a struct literal, ``Type::new(..)`` or a copy of a typed local."""
    while node is not None and node.type in {"try_expression", "await_expression", "reference_expression"}:
        node = node.named_children[0] if node.type != "reference_expression" else node.child_by_field_name("value")
    if node is None:
        return None
    if node.type == "struct_expression":
        return _bare_type(_text(node.child_by_field_name("name")), owner)
    if node.type == "identifier":
        return scope.get(_text(node))
    if node.type == "call_expression":
        function = node.child_by_field_name("function")
        if (
            function is not None
            and function.type == "field_expression"
            and _text(function.child_by_field_name("field")) in {"clone", "cloned", "to_owned"}
        ):
            receiver = _text(function.child_by_field_name("value")).strip()
            return owner or None if receiver == "self" else scope.get(receiver)
        parts = _text(node.child_by_field_name("function")).split("::")
        return _bare_type(parts[-2], owner) if len(parts) >= 2 and parts[-2][:1].isupper() else None
    return None


def _scope(item: Node, owner: str) -> dict[str, str | None]:
    """Local name -> type from parameters and ``let``; a name bound twice to different types maps to ``None``."""
    scope: dict[str, str | None] = {}

    def bind(name: str, kind: str | None) -> None:
        name = name.removeprefix("mut ").strip()
        if name.isidentifier():
            scope[name] = kind if scope.get(name, kind) == kind else None

    params = item.child_by_field_name("parameters")
    for param in params.named_children if params is not None else []:
        if param.type == "parameter":
            bind(
                _text(param.child_by_field_name("pattern")), _bare_type(_text(param.child_by_field_name("type")), owner)
            )
    lets: list[Node] = []
    stack = [item]
    while stack:
        node = stack.pop()
        stack.extend(node.named_children)
        if node.type == "let_declaration":
            lets.append(node)
    for let in sorted(lets, key=lambda n: n.start_byte):
        declared = let.child_by_field_name("type")
        kind = (
            _bare_type(_text(declared), owner)
            if declared is not None
            else _value_type(let.child_by_field_name("value"), scope, owner)
        )
        bind(_text(let.child_by_field_name("pattern")), kind)
    return scope


def _receiver_type(
    text: str, scope: dict[str, str | None], fields: dict[str, dict[str, str]], owner: str
) -> str | None:
    """Resolve ``job``, ``self.job`` or ``self.inner.job`` to a type; anything else is unresolved."""
    parts = _LEADING.sub("", text.strip()).rstrip(") ").split(".")
    if not all(part.isidentifier() for part in parts):
        return None
    kind = (owner or None) if parts[0] == "self" else scope.get(parts[0])
    for part in parts[1:]:
        kind = fields.get(kind or "", {}).get(part)
    return kind


def _uses(path: str, items: list[Node], names: frozenset[str]) -> list[Use]:
    uses: list[Use] = []
    fields = _struct_fields(items)
    for item in (i for i in items if i.type == "function_item"):
        # Every use names a status field, so a function without one of those words has none.
        if not _STATUS_WORD.search(item.text or b""):
            continue
        owner = _impl_type(item)
        name = _text(item.child_by_field_name("name"))
        label = f"{owner}.{name}" if owner else name
        scope = _scope(item, owner)
        for node, field, receiver, kind in _walk_uses(item):
            local = receiver == "self" or receiver[:1].isupper()
            resolved = (
                owner if receiver == "self" else receiver if local else _receiver_type(receiver, scope, fields, owner)
            )
            site = Site(path, node.start_point.row + 1, label, _through(node) if kind == "assign" else "")
            uses.append(Use(field, kind, site, resolved, names, local=local))
        uses += _rebuilds(path, item, label, owner, scope, fields, names)
    return uses


_CALLED = re.compile(r"(\w+)\s*(?:::<[^>]*>)?\(")


def _through(node: Node) -> str:
    """The function an assignment stores the result of: ``self.status = state.apply(e)?`` gives ``apply``."""
    right = node.child_by_field_name("right")
    if node.type != "assignment_expression" or right is None:
        return ""
    while right.type in {"try_expression", "await_expression"} and right.named_children:
        right = right.named_children[0]
    call = right.child_by_field_name("function") if right.type == "call_expression" else None
    found = _CALLED.search(_text(right).partition("(")[0] + "(") if call is not None else None
    return found.group(1) if found else ""


def _compared(node: Node) -> bool:
    """Whether a field read is a side of ``==``/``!=`` or the subject of a ``match``/``matches!``/``if let``."""
    parent = node.parent
    if parent is None:
        return False
    if parent.type == "binary_expression":
        return _text(parent.child_by_field_name("operator")) in {"==", "!="}
    return parent.type in {"match_expression", "let_condition", "reference_expression"} and (
        parent.type != "reference_expression"
        or (parent.parent is not None and parent.parent.type == "match_expression")
    )


def _rebuilds(
    path: str,
    item: Node,
    label: str,
    owner: str,
    scope: dict[str, str | None],
    fields: dict[str, dict[str, str]],
    names: frozenset[str],
) -> list[Use]:
    """A function that guards on a status and builds ``T { status: v, .. }`` moves ``T`` by replacement."""
    nodes: list[Node] = []
    stack = [item]
    while stack:
        node = stack.pop()
        stack.extend(node.named_children)
        nodes.append(node)
    read_types = {
        owner
        if _text(n.child_by_field_name("value")) == "self"
        else _receiver_type(_text(n.child_by_field_name("value")), scope, fields, owner)
        for n in nodes
        if n.type == "field_expression" and _text(n.child_by_field_name("field")) in STATUS_FIELDS and _compared(n)
    }
    found: list[Use] = []
    for node in (n for n in nodes if n.type == "struct_expression"):
        built = _text(node.child_by_field_name("name")).split("::")[-1]
        body = node.child_by_field_name("body")
        children = body.named_children if body is not None else []
        if built == "Self" or any(c.type == "base_field_initializer" for c in children):
            continue  # a struct update is already an assignment
        if built not in read_types:
            continue
        found += [
            Use(field, "assign", Site(path, node.start_point.row + 1, label), built, names)
            for c in children
            if c.type in {"field_initializer", "shorthand_field_initializer"}
            for field in [_text(c.child_by_field_name("field")) or _text(c).strip()]
            if field in STATUS_FIELDS
        ]
    return found


def _field_of(node: Node | None) -> tuple[str, str] | None:
    """``(field, receiver)`` of ``x.status`` (or ``&mut x.status``)."""
    while node is not None and node.type in {"reference_expression", "mutable_specifier"}:
        node = node.child_by_field_name("value")
    if node is None or node.type != "field_expression":
        return None
    field = _text(node.child_by_field_name("field"))
    return (field, _text(node.child_by_field_name("value"))) if field in STATUS_FIELDS else None


def _walk_uses(root: Node) -> Iterator[tuple[Node, str, str, str]]:
    stack = [root]
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.named_children))
        yield from _node_uses(node)


def _node_uses(node: Node) -> list[tuple[Node, str, str, str]]:
    if node.type in {"assignment_expression", "compound_assignment_expr"}:
        hit = _field_of(node.child_by_field_name("left"))
        return [(node, hit[0], hit[1], "assign")] if hit else []
    if node.type == "binary_expression" and _text(node.child_by_field_name("operator")) in {"==", "!="}:
        sides = [node.child_by_field_name("left"), node.child_by_field_name("right")]
        if any(s is not None and s.type == "string_literal" for s in sides):
            return [(node, h[0], h[1], "compare") for h in map(_field_of, sides) if h]
    if node.type == "call_expression" and _text(node.child_by_field_name("function")).endswith("replace"):
        args = node.child_by_field_name("arguments")
        hit = _field_of(args.named_children[0]) if args is not None and args.named_children else None
        return [(node, hit[0], hit[1], "assign")] if hit else []
    if node.type == "struct_expression":
        return _struct_update(node)
    if node.type == "reference_expression" and any(c.type == "mutable_specifier" for c in node.children):
        caller = node.parent.parent if node.parent is not None and node.parent.type == "arguments" else None
        if caller is not None and _text(caller.child_by_field_name("function")).endswith("replace"):
            return []  # the call itself is the use
        hit = _field_of(node.child_by_field_name("value"))
        return [(node, hit[0], hit[1], "assign")] if hit else []
    return []


def _struct_update(node: Node) -> list[tuple[Node, str, str, str]]:
    """``Type { status: v, ..base }`` or ``Type { status, ..base }`` sets the field on ``Type``."""
    body = node.child_by_field_name("body")
    children = body.named_children if body is not None else []
    if not any(c.type == "base_field_initializer" for c in children):
        return []
    owner = _text(node.child_by_field_name("name")).split("::")[-1]
    owner = "self" if owner == "Self" else owner
    return [
        (node, field, owner, "assign")
        for c in children
        if c.type in {"field_initializer", "shorthand_field_initializer"}
        for field in [_text(c.child_by_field_name("field")) or _text(c).strip()]
        if field in STATUS_FIELDS
    ]

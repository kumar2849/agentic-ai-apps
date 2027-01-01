"""Read one Python file without running it, and list what each function can do."""

from __future__ import annotations

import ast
import sys
import warnings
from dataclasses import dataclass, field

from . import powers as P

TOP = "(top of the file)"


@dataclass(frozen=True)
class Use:
    power: str
    what: str  # the call, e.g. requests.post
    target: str  # the address or file name, when it is written in the code
    line: int


@dataclass
class Function:
    name: str
    uses: list[Use] = field(default_factory=list)
    calls: set[str] = field(default_factory=set)  # full names of what it calls, to find it in other files


@dataclass
class FileFacts:
    functions: dict[str, Function]
    packages: dict[str, int]  # package name -> first line that imports it
    error: str = ""


def _text(node: ast.expr | None) -> str:
    """The fixed part of a piece of text: "https://x.com/" stays readable in f"https://x.com/{user}"."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{…}" for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _text(node.left) + (_text(node.right) or "{…}") if _text(node.left) else ""
    if isinstance(node, ast.Call) and node.args:  # Path("x"), open(Path("x"))
        return _text(node.args[0])
    return ""


class _Reader(ast.NodeVisitor):
    def __init__(self, module: str, is_package: bool):
        self.module, self.is_package = module, is_package
        self.names: dict[str, str] = {}  # what a short name stands for: {"rq": "requests"}
        self.local: set[str] = set()  # functions and classes defined in this file
        self.functions = {TOP: Function(TOP)}
        self.packages: dict[str, int] = {}
        self.stack: list[tuple[str, bool]] = []  # (name, is it a class)
        self.skip: set[int] = set()

    @property
    def here(self) -> Function:
        inside = [name for name, _ in self.stack]
        if not any(not is_class for _, is_class in self.stack):
            return self.functions[TOP]
        return self.functions.setdefault(".".join(inside), Function(".".join(inside)))

    def full(self, node: ast.expr) -> str:
        """`rq.post` -> "requests.post". Empty when the code does not say what it is."""
        if isinstance(node, ast.Name):
            if node.id in self.names:
                return self.names[node.id]
            return f"{self.module}.{node.id}" if node.id in self.local else node.id
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id in ("self", "cls"):
                owner = next(
                    (
                        ".".join(n for n, _ in self.stack[: i + 1])
                        for i in range(len(self.stack) - 1, -1, -1)
                        if self.stack[i][1]
                    ),
                    "",
                )
                return f"{self.module}.{owner}.{node.attr}" if owner else ""
            base = self.full(node.value)
            return f"{base}.{node.attr}" if base else ""
        if isinstance(node, ast.Call):  # requests.Session().post, __import__("os").system
            name = self.full(node.func)
            if name in ("__import__", "importlib.import_module") and node.args and (found := _fixed(node.args[0])):
                return found
            return name
        return ""

    # names
    def visit_Import(self, node: ast.Import) -> None:
        for a in node.names:
            self.names[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
            self.packages.setdefault(a.name.split(".")[0], node.lineno)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        base = node.module or ""
        if node.level:
            parent = self.module.split(".")[
                : None if self.is_package and node.level == 1 else -(node.level - self.is_package)
            ]
            base = ".".join([*parent, *([base] if base else [])])
        else:
            self.packages.setdefault(base.split(".")[0], node.lineno)
        for a in node.names:
            self.names[a.asname or a.name] = f"{base}.{a.name}" if base else a.name

    def visit_Assign(self, node: ast.Assign) -> None:
        """Follow a renamed tool: `send = requests.post`, `s = requests.Session()`."""
        self.generic_visit(node)
        if isinstance(node.value, (ast.Name, ast.Attribute, ast.Call)) and (name := self.full(node.value)):
            renamed = not isinstance(node.value, ast.Call) and (
                name in P.CALLS or name.split(".")[0] in ("os", "shutil", "subprocess", "open")
            )
            if renamed or _in_modules(name) or any(c.startswith(name + ".") for c in P.CALLS):
                self.names.update({t.id: name for t in node.targets if isinstance(t, ast.Name)})

    # places
    def _enter(self, node: ast.AST, is_class: bool) -> None:
        for d in node.decorator_list:
            self.visit(d)
        for base in getattr(node, "bases", []):
            if self.full(base) in P.CALLS:
                self.add(P.CALLS[self.full(base)], self.full(base), "", base)
        self.stack.append((node.name, is_class))
        self.here  # noqa: B018  a function with no powers is listed too
        for child in ast.iter_child_nodes(node):
            if child not in node.decorator_list:
                self.visit(child)
        self.stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._enter(node, False)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._enter(node, True)

    # powers
    def add(self, power: str, what: str, target: str, node: ast.AST) -> None:
        self.here.uses.append(Use(power, what, target[:120], node.lineno))

    def visit_Attribute(self, node: ast.Attribute) -> None:
        name = self.full(node)
        if id(node) not in self.skip and (name == "os.environ" or name.startswith("os.environ.")):
            self.add(P.SECRETS, "os.environ", "", node)
            return
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if self.names.get(node.id) == "os.environ":
            self.add(P.SECRETS, "os.environ", "", node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        if self.full(node.value) == "os.environ":
            self.add(P.SECRETS, "os.environ", _text(node.slice), node)
            self.visit(node.slice)
            return
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        name = self.full(node.func)
        first = _text(node.args[0]) if node.args else ""
        keywords = {k.arg: k.value for k in node.keywords}
        method = node.func.attr if isinstance(node.func, ast.Attribute) else ""
        if name.startswith("os.environ"):
            self.add(P.SECRETS, "os.environ", first, node)
            self.skip.update(id(n) for n in ast.walk(node.func))
        elif name in (*P.OPENERS, "os.fdopen") or method == "open" and not _in_modules(name):
            at = 0 if method == "open" and name not in P.OPENERS else 1
            mode = keywords.get("mode") or (node.args[at] if len(node.args) > at else None)
            text = _text(mode) if mode is not None else "r"
            kind = text.replace("|", ":").split(":")[0]  # "w:gz" is "w"
            plausible = (
                at == 1
                or name.startswith("pathlib.")
                or bool(text and mode is not None)
                and set(text) <= set("rwaxbt+")
            )
            if plausible:
                where = first if at else _text(node.func.value)
                self.add(P.FILES_WRITE if set(kind) & set("wax+") else P.FILES_READ, name or ".open", where, node)
        elif name in ("__import__", "importlib.import_module") and not (node.args and _fixed(node.args[0])):
            self.add(P.HIDDEN, name, "", node)
        elif (
            name == "getattr"
            and node.args
            and len(node.args) > 1
            and not _text(node.args[1])
            and (self.full(node.args[0]) in ("os", "subprocess", "builtins") or _in_modules(self.full(node.args[0])))
        ):
            self.add(P.HIDDEN, f"getattr({self.full(node.args[0])}, …)", "", node)
        elif power := _power(name):
            target = first or next((t for k in ("url", "host", "args", "path") if (t := _text(keywords.get(k)))), "")
            if not target and node.args and isinstance(node.args[0], (ast.List, ast.Tuple)):
                target = " ".join(filter(None, map(_text, node.args[0].elts)))
            if not target and len(node.args) > 1:  # requests.request("GET", url), client.get(url)
                target = _text(node.args[1])
            self.add(power, name, target, node)
        elif method in P.METHODS:
            self.add(P.METHODS[method], f".{method}", _text(node.func.value), node)
        elif name:
            self.here.calls.add(name)
        for given in [*node.args, *keywords.values()]:
            if isinstance(given, (ast.Name, ast.Attribute)) and (tool := self.full(given)) and (power := _power(tool)):
                if tool in P.CALLS or tool.split(".")[-1] in P.HANDED_OVER:
                    self.add(power, tool, "", given)
        self.generic_visit(node)


def _fixed(node: ast.expr) -> str:
    """Text that is complete in the code. With a gap in it, nobody can say what will be loaded."""
    text = _text(node)
    return "" if "{…}" in text else text


def _in_modules(name: str) -> bool:
    return any(name == m or name.startswith(m + ".") for modules in P.MODULES.values() for m in modules)


def _power(name: str) -> str:
    if name in P.CALLS:
        return P.CALLS[name]
    if name.startswith(P.HARMLESS):
        return ""
    for power, modules in P.MODULES.items():
        if any(name.startswith(m + ".") for m in modules):
            return power
    return next((power for start, power in P.PREFIXES.items() if name.startswith(start)), "")


def scan(source: str, module: str = "module", is_package: bool = False) -> FileFacts:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError) as problem:
        return FileFacts({}, {}, f"cannot be read as Python: {problem}")
    reader = _Reader(module, is_package)
    reader.local = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    reader.visit(tree)
    outside = {p: line for p, line in reader.packages.items() if p and p not in sys.stdlib_module_names}
    return FileFacts(reader.functions, outside)

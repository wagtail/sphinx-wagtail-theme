"""Links from the documentation of Python objects to their source code on GitHub.

This is separate from the theme's own setup, for use with ``sphinx.ext.linkcode``.
"""

import ast
import functools
import importlib.util
import inspect
import os


def _collect(node, prefix, definitions, instance_attributes):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.ClassDef):
            name = prefix + child.name
            definitions.setdefault(name, child.lineno)
            _collect(child, f"{name}.", definitions, instance_attributes)
        elif isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
            definitions.setdefault(prefix + child.name, child.lineno)
            for target in ast.walk(child) if prefix else ():
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.ctx, ast.Store)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                ):
                    instance_attributes.setdefault(prefix + target.attr, target.lineno)
        elif isinstance(child, ast.Assign | ast.AnnAssign):
            targets = child.targets if isinstance(child, ast.Assign) else [child.target]
            for target in targets:
                for name in ast.walk(target):
                    if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Store):
                        definitions.setdefault(prefix + name.id, child.lineno)
        elif isinstance(child, ast.stmt | ast.ExceptHandler):
            # Definitions can be nested in statements such as `if` and `try`.
            _collect(child, prefix, definitions, instance_attributes)


@functools.cache
def _parse_module(module_name):
    """Return the line numbers of definitions, and the origins of imported names."""
    try:
        module = importlib.import_module(module_name)
        tree = ast.parse(inspect.getsource(module))
    except Exception:  # noqa: BLE001 (it can be compiled, or fail to import)
        return {}, {}
    definitions, instance_attributes = {}, {}
    _collect(tree, "", definitions, instance_attributes)
    imports = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            origin = "." * node.level + (node.module or "")
            origin = importlib.util.resolve_name(origin, module.__package__)
            for alias in node.names:
                imports.setdefault(alias.asname or alias.name, (origin, alias.name))
    return instance_attributes | definitions, imports


def _find_definition(module_name, fullname):
    """Return the module and line number of a definition, following imports."""
    seen = set()
    while (module_name, fullname) not in seen:
        seen.add((module_name, fullname))
        definitions, imports = _parse_module(module_name)
        if line := definitions.get(fullname):
            return module_name, line
        name, dot, rest = fullname.partition(".")
        if name in imports:
            module_name, name = imports[name]
            fullname = name + dot + rest
    return None


def _split_name(dotted_name):
    """Split a name into the innermost module and the name within that module."""
    module_name, _, fullname = dotted_name.rpartition(".")
    while module_name:
        try:
            importlib.import_module(module_name)
        except Exception:  # noqa: BLE001 (importing can raise anything)
            module_name, _, parent = module_name.rpartition(".")
            fullname = f"{parent}.{fullname}"
        else:
            return module_name, fullname
    return None


def _get_candidates(module_name, fullname):
    """Yield the places where an object may be defined, in order of preference."""
    yield module_name, fullname

    # Otherwise, it is inherited, or imported in a way that is not in the source.
    *parents, name = fullname.split(".")
    owner = importlib.import_module(module_name)
    try:
        for parent in parents:
            owner = getattr(owner, parent)
    except AttributeError:
        return
    if inspect.isclass(owner):
        for cls in owner.__mro__:
            yield cls.__module__, f"{cls.__qualname__}.{name}"
    else:
        obj = getattr(owner, name, None)
        if inspect.isclass(obj) or inspect.isroutine(obj):
            yield obj.__module__, obj.__qualname__


def github_linkcode_resolve(repository_url, packages, *, source_dir="", ref=None):
    """Return a function for the ``linkcode_resolve`` setting of ``sphinx.ext.linkcode``.

    :param repository_url: The URL of the repository on GitHub.
    :param packages: The names of the top-level packages or modules in the repository.
        Objects that are defined elsewhere do not get a link.
    :param source_dir: The directory in the repository that contains the packages.
    :param ref: The commit, tag or branch to link to. Defaults to the commit that is
        being built on Read the Docs, or ``main`` elsewhere.
    """
    ref = ref or os.environ.get("READTHEDOCS_GIT_COMMIT_HASH") or "main"
    base_url = "/".join(
        part.strip("/") for part in (repository_url, "blob", ref, source_dir) if part
    )

    def in_packages(name):
        return bool(name) and name.partition(".")[0] in packages

    def linkcode_resolve(domain, info):
        if domain != "py":
            return None
        # The name can already include the module, for example in `.. class:: a.b.C`.
        for name in (f"{info['module']}.{info['fullname']}", info["fullname"]):
            if not in_packages(name) or not (location := _split_name(name)):
                continue
            for candidate in _get_candidates(*location):
                definition = _find_definition(*candidate)
                if definition and in_packages(definition[0]):
                    module_name, line = definition
                    module = importlib.import_module(module_name)
                    path = module_name.replace(".", "/")
                    path += "/__init__.py" if hasattr(module, "__path__") else ".py"
                    return f"{base_url}/{path}#L{line}"
        return None

    return linkcode_resolve

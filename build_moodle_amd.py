#!/usr/bin/env python3
"""
Moodle ES Module -> Named AMD Builder (Line-Number Preserving)

Converts Moodle ES6 modules in `*/amd/src/**/*.js` into Moodle-compatible
named AMD modules in `*/amd/build/**/*.min.js` without Node/Grunt, while
preserving 1:1 line numbers with the original source files.

Author: Nexterday (https://github.com/nexterday/)
Copyright (c) 2026 Nexterday
"""

__author__ = "Nexterday (https://github.com/nexterday/)"
__copyright__ = "Copyright (c) 2026 Nexterday"

import argparse
import logging
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("moodle-amd-builder")

# Standard Moodle subsystem & plugin directory mappings (relative to Moodle root)
MOODLE_PLUGIN_TYPES: Dict[str, str] = {
    "lib": "core",
    "mod": "mod",
    "blocks": "block",
    "question/type": "qtype",
    "question/behaviour": "qbehaviour",
    "question/format": "qformat",
    "question/bank": "qbank",
    "course/format": "format",
    "report": "report",
    "grade/report": "gradereport",
    "grade/export": "gradeexport",
    "grade/import": "gradeimport",
    "grade/grading/form": "gradingform",
    "admin/tool": "tool",
    "admin/report": "report",
    "auth": "auth",
    "enrol": "enrol",
    "theme": "theme",
    "local": "local",
    "filter": "filter",
    "repository": "repository",
    "portfolio": "portfolio",
    "plagiarism": "plagiarism",
    "message/output": "message",
    "availability/condition": "availability",
    "calendartype": "calendartype",
    "contenttype": "contenttype",
    "customfield/field": "customfield",
    "datafield": "datafield",
    "datapreset": "datapreset",
    "editor": "editor",
    "lib/editor/atto/plugins": "atto",
    "lib/editor/tiny/plugins": "tiny",
    "media/player": "media",
    "search/engine": "search",
    "user/profile/field": "profilefield",
    "webservice": "webservice",
    "cache/stores": "cachestore",
    "cache/locks": "cachelock",
    "fileconverter": "fileconverter",
    "lti/source": "ltisource",
    "mod/assign/submission": "assignsubmission",
    "mod/assign/feedback": "assignfeedback",
    "mod/quiz/accessrule": "quizaccess",
    "mod/quiz/report": "quiz",
    "mod/workshop/form": "workshopform",
    "mod/workshop/allocation": "workshopallocation",
    "mod/workshop/eval": "workshopeval",
}


def resolve_moodle_component(amd_dir: Path, moodle_root: Optional[Path] = None) -> str:
    """
    Determine the frankenstyle component name (e.g. 'core', 'mod_forum', 'tool_lp')
    from an `amd` directory path.
    """
    plugin_dir = amd_dir.parent.resolve()

    # 1. Check version.php for explicit $plugin->component = 'type_name';
    version_file = plugin_dir / "version.php"
    if version_file.exists():
        content = version_file.read_text(encoding="utf-8", errors="ignore")
        match = re.search(r"\$plugin->component\s*=\s*['\"]([a-z0-9_]+)['\"]", content)
        if match:
            return match.group(1)

    # 2. Match against Moodle root directory structure
    if moodle_root:
        try:
            rel_path = plugin_dir.relative_to(moodle_root.resolve()).as_posix()
            if rel_path == "lib":
                return "core"
            for prefix in sorted(MOODLE_PLUGIN_TYPES.keys(), key=len, reverse=True):
                ptype = MOODLE_PLUGIN_TYPES[prefix]
                if rel_path == prefix:
                    return ptype
                if rel_path.startswith(prefix + "/"):
                    plugin_name = rel_path[len(prefix) + 1 :].split("/")[0]
                    return f"{ptype}_{plugin_name}"
        except ValueError:
            pass

    # 3. Fallback heuristic for standalone plugin checkouts
    parent_name = plugin_dir.parent.name
    dir_name = plugin_dir.name
    if dir_name == "lib":
        return "core"
    if parent_name in MOODLE_PLUGIN_TYPES:
        return f"{MOODLE_PLUGIN_TYPES[parent_name]}_{dir_name}"

    # Strip common repo prefixes like 'moodle-mod_custom' -> 'mod_custom'
    cleaned = re.sub(r"^moodle-", "", dir_name)
    if "_" in cleaned:
        return cleaned

    raise ValueError(
        f"Could not determine Moodle component for {plugin_dir}. "
        "Pass --component or ensure version.php exists."
    )


def get_module_id(src_file: Path, src_root: Path, component: str) -> str:
    """Compute AMD module ID, e.g., 'mod_assign/local/grader'."""
    rel_module = src_file.relative_to(src_root).with_suffix("").as_posix()
    return f"{component}/{rel_module}"


def resolve_import_specifier(specifier: str, current_module_id: str) -> str:
    """Resolve relative imports ('./foo', '../bar') to full Moodle AMD module IDs."""
    if not specifier.startswith("."):
        return specifier
    base_parts = current_module_id.split("/")[:-1]
    for part in specifier.split("/"):
        if part == "." or part == "":
            continue
        elif part == "..":
            if len(base_parts) > 1:
                base_parts.pop()
        else:
            base_parts.append(part)
    resolved = "/".join(base_parts)
    return re.sub(r"\.js$", "", resolved)


def mask_comments_and_strings(code: str) -> Tuple[str, List[str]]:
    """
    Replace string literals and comments with line-count-preserving placeholders
    so regex parsing never accidentally matches import/export inside strings/comments.
    """
    tokens: List[str] = []
    pattern = re.compile(
        r"""
        (?P<block_comment>/\*[\s\S]*?\*/) |
        (?P<line_comment>//[^\n]*) |
        (?P<template>`(?:\\[\s\S]|[^\\`])*`) |
        (?P<dq>"(?:\\.|[^"\\\n])*") |
        (?P<sq>'(?:\\.|[^'\\\n])*')
        """,
        re.VERBOSE,
    )

    def replacer(match: re.Match) -> str:
        text = match.group(0)
        idx = len(tokens)
        tokens.append(text)
        newlines = text.count("\n")
        return f"__TOK_{idx}__" + ("\n" * newlines)

    masked = pattern.sub(replacer, code)
    return masked, tokens


def unmask_tokens(code: str, tokens: List[str]) -> str:
    """Restore masked strings and comments."""
    def replacer(match: re.Match) -> str:
        idx = int(match.group(1))
        return tokens[idx]

    return re.sub(r"__TOK_(\d+)__(?:\n*)", replacer, code)


def _restore_inline(text: str, tokens: List[str]) -> str:
    """Restore tokens inside a single statement without extra trailing newlines."""
    return re.sub(r"__TOK_(\d+)__", lambda m: tokens[int(m.group(1))], text)


def _parse_named_bindings(clause: str) -> List[Tuple[str, str]]:
    """Parse '{ a, b as c }' into [('a', 'a'), ('b', 'c')]."""
    inner = clause.strip().lstrip("{").rstrip("}").strip()
    if not inner:
        return []
    pairs: List[Tuple[str, str]] = []
    for item in inner.split(","):
        item = item.strip()
        if not item:
            continue
        if re.search(r"\bas\b", item):
            orig, alias = re.split(r"\s+as\s+", item, maxsplit=1)
            pairs.append((orig.strip(), alias.strip()))
        else:
            pairs.append((item, item))
    return pairs


def _format_single_line_replacement(replacement: str, original_span: str) -> str:
    """
    Ensure a multi-line statement replacement occupies the exact same number
    of newlines as the original span so subsequent line numbers never shift.
    """
    orig_newlines = original_span.count("\n")
    rep_newlines = replacement.count("\n")
    diff = orig_newlines - rep_newlines
    if diff > 0:
        return replacement + ("\n" * diff)
    return replacement


def transpile_esm_to_amd(source: str, module_id: str) -> str:
    """
    Transform a Moodle ES module into a named AMD module while preserving
    1:1 line numbering with `source`.
    """
    masked, tokens = mask_comments_and_strings(source)

    # Check if file is already written in legacy AMD define(...) format
    if re.search(r"(?:^|\n)\s*define\s*\(", masked):
        anon_define = re.compile(r"(\bdefine\s*\(\s*)(\[|function\b)")
        if anon_define.search(masked):
            masked = anon_define.sub(rf'\1"{module_id}", \2', masked, count=1)
        return unmask_tokens(masked, tokens)

    dependencies: List[str] = []
    factory_params: List[str] = []
    post_header_vars: List[str] = []
    has_named_exports = False
    default_export_expr: Optional[str] = None
    dep_counter = 0

    def register_dep(raw_spec: str, preferred_param: Optional[str] = None) -> str:
        nonlocal dep_counter
        resolved = resolve_import_specifier(raw_spec, module_id)
        if resolved in dependencies:
            idx = dependencies.index(resolved)
            return factory_params[idx]
        param = preferred_param or f"_dep{dep_counter}"
        if param in factory_params:
            param = f"{param}_{dep_counter}"
        dep_counter += 1
        dependencies.append(resolved)
        factory_params.append(param)
        return param

    # --- 1. Process all `import` statements ---
    import_pattern = re.compile(
        r"""
        ^[ \t]*import\s+
        (?:
            (?P<side_effect>__TOK_\d+__)
            |
            (?P<clause>[\s\S]*?)\s+from\s+(?P<spec>__TOK_\d+__)
        )
        [ \t]*;?[ \t]*$
        """,
        re.MULTILINE | re.VERBOSE,
    )

    def handle_import(match: re.Match) -> str:
        span = match.group(0)
        if match.group("side_effect"):
            raw_spec = _restore_inline(match.group("side_effect"), tokens).strip("'\"")
            register_dep(raw_spec)
            return _format_single_line_replacement("", span)

        clause = " ".join(match.group("clause").split())
        raw_spec = _restore_inline(match.group("spec"), tokens).strip("'\"")

        # Case A: import * as Foo from 'mod'
        ns_match = re.match(r"^\*\s+as\s+([A-Za-z_$][\w$]*)$", clause)
        if ns_match:
            alias = ns_match.group(1)
            register_dep(raw_spec, alias)
            return _format_single_line_replacement("", span)

        # Case B: import Foo from 'mod' (Default import)
        def_match = re.match(r"^([A-Za-z_$][\w$]*)$", clause)
        if def_match:
            alias = def_match.group(1)
            param = register_dep(raw_spec, alias)
            code = f"var {alias} = ({param} && {param}.__esModule) ? {param}.default : {param};"
            if alias == param:
                idx = factory_params.index(param)
                raw_param = f"_raw_{alias}"
                factory_params[idx] = raw_param
                code = f"var {alias} = ({raw_param} && {raw_param}.__esModule) ? {raw_param}.default : {raw_param};"
            return _format_single_line_replacement(code, span)

        # Case C: import { a, b as c } from 'mod'
        if clause.startswith("{") and clause.endswith("}"):
            param = register_dep(raw_spec)
            bindings = _parse_named_bindings(clause)
            assigns = " ".join(f"var {alias} = {param}.{orig};" for orig, alias in bindings)
            return _format_single_line_replacement(assigns, span)

        # Case D: import Foo, { a, b as c } from 'mod'
        mixed_match = re.match(r"^([A-Za-z_$][\w$]*)\s*,\s*({[\s\S]*})$", clause)
        if mixed_match:
            def_alias = mixed_match.group(1)
            bindings = _parse_named_bindings(mixed_match.group(2))
            param = register_dep(raw_spec, f"_raw_{def_alias}")
            parts = [
                f"var {def_alias} = ({param} && {param}.__esModule) ? {param}.default : {param};"
            ]
            parts.extend(f"var {alias} = {param}.{orig};" for orig, alias in bindings)
            return _format_single_line_replacement(" ".join(parts), span)

        # Case E: import Foo, * as Bar from 'mod'
        mixed_ns_match = re.match(
            r"^([A-Za-z_$][\w$]*)\s*,\s*\*\s+as\s+([A-Za-z_$][\w$]*)$", clause
        )
        if mixed_ns_match:
            def_alias, ns_alias = mixed_ns_match.group(1), mixed_ns_match.group(2)
            param = register_dep(raw_spec, ns_alias)
            code = f"var {def_alias} = ({param} && {param}.__esModule) ? {param}.default : {param};"
            return _format_single_line_replacement(code, span)

        return span

    masked = import_pattern.sub(handle_import, masked)

    # --- 2. Process `export ... from '...'` re-exports ---
    reexport_pattern = re.compile(
        r"""
        ^[ \t]*export\s+
        (?P<clause>\*|{[\s\S]*?})\s+
        from\s+(?P<spec>__TOK_\d+__)
        [ \t]*;?[ \t]*$
        """,
        re.MULTILINE | re.VERBOSE,
    )

    def handle_reexport(match: re.Match) -> str:
        nonlocal has_named_exports
        has_named_exports = True
        span = match.group(0)
        clause = " ".join(match.group("clause").split())
        raw_spec = _restore_inline(match.group("spec"), tokens).strip("'\"")
        param = register_dep(raw_spec)
        if clause == "*":
            code = f"Object.keys({param}).forEach(function(k) {{ if (k !== 'default') exports[k] = {param}[k]; }});"
        else:
            bindings = _parse_named_bindings(clause)
            code = " ".join(f"exports.{alias} = {param}.{orig};" for orig, alias in bindings)
        return _format_single_line_replacement(code, span)

    masked = reexport_pattern.sub(handle_reexport, masked)

    # --- 3. Process `export default ...` ---
    def_decl_pattern = re.compile(
        r"^([ \t]*)export\s+default\s+((?:async\s+)?function\b|class\b)",
        re.MULTILINE,
    )
    if def_decl_pattern.search(masked):
        default_export_expr = "_defaultExport"
        masked = def_decl_pattern.sub(r"\1var _defaultExport = \2", masked, count=1)

    def_expr_pattern = re.compile(
        r"^([ \t]*)export\s+default\s+",
        re.MULTILINE,
    )
    if default_export_expr is None and def_expr_pattern.search(masked):
        default_export_expr = "_defaultExport"
        masked = def_expr_pattern.sub(r"\1var _defaultExport = ", masked, count=1)

    # --- 4. Process named exports ---
    export_var_pattern = re.compile(
        r"^([ \t]*)export\s+(const|let|var)\s+([A-Za-z_$][\w$]*)",
        re.MULTILINE,
    )

    def handle_export_var(match: re.Match) -> str:
        nonlocal has_named_exports
        has_named_exports = True
        indent, kind, name = match.group(1), match.group(2), match.group(3)
        post_header_vars.append(f"exports.{name} = {name};")
        return f"{indent}{kind} {name}"

    masked = export_var_pattern.sub(handle_export_var, masked)

    export_fn_cls_pattern = re.compile(
        r"^([ \t]*)export\s+((?:async\s+)?function\*?|class)\s+([A-Za-z_$][\w$]*)",
        re.MULTILINE,
    )

    def handle_export_fn_cls(match: re.Match) -> str:
        nonlocal has_named_exports
        has_named_exports = True
        indent, decl, name = match.group(1), match.group(2), match.group(3)
        post_header_vars.append(f"exports.{name} = {name};")
        return f"{indent}{decl} {name}"

    masked = export_fn_cls_pattern.sub(handle_export_fn_cls, masked)

    export_list_pattern = re.compile(
        r"^[ \t]*export\s*({[\s\S]*?})[ \t]*;?[ \t]*$",
        re.MULTILINE,
    )

    def handle_export_list(match: re.Match) -> str:
        nonlocal has_named_exports
        span = match.group(0)
        bindings = _parse_named_bindings(match.group(1))
        assigns: List[str] = []
        for orig, alias in bindings:
            if alias == "default":
                nonlocal default_export_expr
                default_export_expr = orig
            else:
                has_named_exports = True
                assigns.append(f"exports.{alias} = {orig};")
        return _format_single_line_replacement(" ".join(assigns), span)

    masked = export_list_pattern.sub(handle_export_list, masked)

    # --- 5. Assemble AMD wrapper without adding leading/trailing lines ---
    needs_exports_obj = has_named_exports and default_export_expr is None
    if needs_exports_obj:
        dependencies.insert(0, "exports")
        factory_params.insert(0, "exports")

    deps_json = "[" + ", ".join(f'"{d}"' for d in dependencies) + "]"
    params_str = ", ".join(factory_params)

    lines = masked.split("\n")
    header = f'define("{module_id}", {deps_json}, function({params_str}) {{ "use strict"; '
    if needs_exports_obj:
        header += 'Object.defineProperty(exports, "__esModule", {value: true}); '

    lines[0] = header + lines[0]

    footer_parts: List[str] = []
    if needs_exports_obj and post_header_vars:
        footer_parts.extend(post_header_vars)

    if default_export_expr is not None:
        footer_parts.append(f"return {default_export_expr};")
    elif needs_exports_obj:
        footer_parts.append("return exports;")

    footer = (" " + " ".join(footer_parts) if footer_parts else "") + " });"
    lines[-1] = lines[-1] + footer

    result = "\n".join(lines)
    return unmask_tokens(result, tokens)


def discover_amd_dirs(target: Path) -> List[Path]:
    """Find all `amd` directories containing `src/` under `target`."""
    if target.name == "amd" and (target / "src").is_dir():
        return [target]
    if (target / "amd" / "src").is_dir():
        return [target / "amd"]

    amd_dirs: List[Path] = []
    for src_dir in sorted(target.rglob("amd/src")):
        if any(part in {"node_modules", ".git", "vendor"} for part in src_dir.parts):
            continue
        amd_dirs.append(src_dir.parent)
    return amd_dirs


def build_single_file(
    src_file: Path,
    src_dir: Path,
    build_dir: Path,
    component: str,
) -> Path:
    """Compile a single ES module source file into its `.min.js` AMD target."""
    module_id = get_module_id(src_file, src_dir, component)
    rel_out = src_file.relative_to(src_dir).with_suffix(".min.js")
    out_file = build_dir / rel_out

    source_code = src_file.read_text(encoding="utf-8")
    amd_code = transpile_esm_to_amd(source_code, module_id)

    src_lines = len(source_code.splitlines())
    out_lines = len(amd_code.splitlines())
    if src_lines != out_lines:
        logger.warning(
            "Line count drift in %s: src=%d, build=%d", module_id, src_lines, out_lines
        )

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(amd_code, encoding="utf-8")
    logger.info("Built %s -> %s (%d lines)", module_id, out_file, out_lines)
    return out_file


def build_amd_directory(
    amd_dir: Path,
    moodle_root: Optional[Path] = None,
    component_override: Optional[str] = None,
) -> int:
    """Build all JS files in `<plugin>/amd/src/` into `<plugin>/amd/build/*.min.js`."""
    src_dir = amd_dir / "src"
    build_dir = amd_dir / "build"

    if not src_dir.is_dir():
        logger.warning("Skipping %s (no amd/src directory found)", amd_dir)
        return 0

    component = component_override or resolve_moodle_component(amd_dir, moodle_root)
    js_files = sorted(src_dir.rglob("*.js"))
    count = 0

    for src_file in js_files:
        build_single_file(src_file, src_dir, build_dir, component)
        count += 1

    return count


def watch_targets(
    target: Path,
    moodle_root: Optional[Path],
    component_override: Optional[str],
    interval: float = 0.5,
) -> None:
    """
    Poll `*/amd/src/**/*.js` for changes, incrementally rebuilding modified or
    added files and cleaning up orphaned `.min.js` outputs when sources are deleted.
    """
    mtimes: Dict[Path, float] = {}
    file_meta: Dict[Path, Tuple[Path, Path, str]] = {}

    def scan_and_sync(initial: bool = False) -> None:
        current_files: Dict[Path, Tuple[Path, Path, str]] = {}
        for amd_dir in discover_amd_dirs(target):
            src_dir = amd_dir / "src"
            build_dir = amd_dir / "build"
            try:
                component = component_override or resolve_moodle_component(amd_dir, moodle_root)
            except ValueError as exc:
                if initial:
                    logger.warning("Skipping %s: %s", amd_dir, exc)
                continue

            for src_file in src_dir.rglob("*.js"):
                current_files[src_file] = (src_dir, build_dir, component)

        # 1. Detect new or modified files
        for src_file, (src_dir, build_dir, component) in sorted(current_files.items()):
            try:
                mtime = src_file.stat().st_mtime
            except FileNotFoundError:
                continue

            prev_mtime = mtimes.get(src_file)
            if prev_mtime is None or mtime > prev_mtime:
                try:
                    build_single_file(src_file, src_dir, build_dir, component)
                    mtimes[src_file] = mtime
                    file_meta[src_file] = (src_dir, build_dir, component)
                except Exception as exc:
                    logger.error("Error building %s: %s", src_file, exc)

        # 2. Detect deleted source files and clean up corresponding build artifacts
        deleted_files = set(mtimes.keys()) - set(current_files.keys())
        for deleted_src in sorted(deleted_files):
            old_src_dir, old_build_dir, _ = file_meta[deleted_src]
            out_file = old_build_dir / deleted_src.relative_to(old_src_dir).with_suffix(".min.js")
            if out_file.exists():
                out_file.unlink()
                logger.info("Removed orphaned build file %s", out_file)
            del mtimes[deleted_src]
            del file_meta[deleted_src]

    scan_and_sync(initial=True)
    logger.info("Watching %s for AMD source changes (Ctrl+C to stop)...", target)

    try:
        while True:
            time.sleep(interval)
            scan_and_sync(initial=False)
    except KeyboardInterrupt:
        logger.info("Watch mode stopped.")


def find_moodle_root(start_path: Path) -> Optional[Path]:
    """Walk up directories to find Moodle's root (containing version.php and lib/moodlelib.php)."""
    current = start_path.resolve()
    for parent in [current, *current.parents]:
        if (parent / "version.php").exists() and (parent / "lib" / "moodlelib.php").exists():
            return parent
    return None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build Moodle-style named AMD modules from ES module sources while preserving line numbers."
    )
    parser.add_argument(
        "target",
        type=Path,
        nargs="?",
        default=Path.cwd(),
        help="Path to Moodle root, a specific plugin directory, or an 'amd' folder (default: current directory)",
    )
    parser.add_argument(
        "-c",
        "--component",
        type=str,
        default=None,
        help="Explicit frankenstyle component name (e.g., mod_myplugin) when building a single plugin",
    )
    parser.add_argument(
        "-w",
        "--watch",
        action="store_true",
        help="Watch amd/src/**/*.js for changes and rebuild automatically on save",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0.5,
        help="Polling interval in seconds for --watch mode (default: 0.5)",
    )
    args = parser.parse_args()

    target = args.target.resolve()
    if not target.exists():
        raise SystemExit(f"Target path does not exist: {target}")

    moodle_root = find_moodle_root(target)

    if args.watch:
        watch_targets(target, moodle_root, args.component, args.interval)
        return

    total_built = 0
    for amd_dir in discover_amd_dirs(target):
        total_built += build_amd_directory(amd_dir, moodle_root, args.component)

    logger.info("Done. Built %d Moodle AMD module(s).", total_built)


if __name__ == "__main__":
    main()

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
import json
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


_component_cache: Dict[Path, Dict[str, str]] = {}


def _below_public(folder: str) -> str:
    return folder[len("public/"):] if folder.startswith("public/") else folder


def load_component_map(moodle_root: Path) -> Dict[str, str]:
    """
    Read the folders of core subsystems and plugin types from `lib/components.json`,
    and those of subplugins from `db/subplugins.json` of each plugin.

    Subsystems map to a full name ('admin' -> 'core_admin'), plugin types end with a
    slash ('mod/' -> 'mod').
    """
    root = moodle_root.resolve()
    if root in _component_cache:
        return _component_cache[root]
    result: Dict[str, str] = {"lib": "core"}
    # From Moodle 5.1 on the list stands beside `public`, and its paths begin with `public/`.
    lists = [folder / "lib" / "components.json" for folder in (root, root.parent)]
    components = next((path for path in lists if path.exists()), None)
    if components:
        data = json.loads(components.read_text(encoding="utf-8"))
        for name, folder in data.get("subsystems", {}).items():
            if folder:
                result[_below_public(folder)] = f"core_{name}"
        for ptype, folder in data.get("plugintypes", {}).items():
            result[_below_public(folder) + "/"] = ptype
    else:
        for folder, ptype in MOODLE_PLUGIN_TYPES.items():
            if folder != "lib":
                result[folder + "/"] = ptype
    for folder in [key for key in result if key.endswith("/")]:
        for subplugins in root.glob(f"{folder}*/db/subplugins.json"):
            plugin = subplugins.parent.parent.relative_to(root).as_posix()
            data = json.loads(subplugins.read_text(encoding="utf-8"))
            for ptype, subfolder in data.get("subplugintypes", {}).items():
                result[f"{plugin}/{subfolder}/"] = ptype
            for ptype, subfolder in data.get("plugintypes", {}).items():
                # The older key holds paths from the Moodle root.
                result.setdefault(_below_public(subfolder) + "/", ptype)
    _component_cache[root] = result
    return result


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
            component_map = load_component_map(moodle_root)
            if rel_path in component_map:
                return component_map[rel_path]
            parent, _, name = rel_path.rpartition("/")
            if parent + "/" in component_map:
                return f"{component_map[parent + '/']}_{name}"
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


_REGEX_KEYWORDS = {
    "return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do", "instanceof", "yield", "await",
}


def _skip_quoted(code: str, start: int) -> int:
    """Return the index behind the string that starts at `start`."""
    quote = code[start]
    i = start + 1
    while i < len(code) and code[i] != quote and code[i] != "\n":
        i += 2 if code[i] == "\\" else 1
    return min(i + 1, len(code))


def _skip_block_comment(code: str, start: int) -> int:
    end = code.find("*/", start + 2)
    return len(code) if end < 0 else end + 2


def _skip_line_comment(code: str, start: int) -> int:
    end = code.find("\n", start)
    return len(code) if end < 0 else end


def _skip_template(code: str, start: int) -> int:
    """Return the index behind a template literal, which may hold further templates in `${...}`."""
    i = start + 1
    while i < len(code):
        if code[i] == "\\":
            i += 2
        elif code[i] == "`":
            return i + 1
        elif code.startswith("${", i):
            i += 2
            expression = i
            depth = 1
            while i < len(code) and depth:
                char = code[i]
                if char in "'\"":
                    i = _skip_quoted(code, i)
                elif char == "`":
                    i = _skip_template(code, i)
                elif code.startswith("/*", i):
                    i = _skip_block_comment(code, i)
                elif code.startswith("//", i):
                    i = _skip_line_comment(code, i)
                elif char == "/" and _regex_may_start(code[expression:i]):
                    i = max(_skip_regex(code, i), i + 1)
                else:
                    depth += {"{": 1, "}": -1}.get(char, 0)
                    i += 1
        else:
            i += 1
    return len(code)


def _skip_regex(code: str, start: int) -> int:
    """Return the index behind a regular expression literal, or `start` if there is none."""
    i = start + 1
    in_class = False
    while i < len(code) and code[i] != "\n":
        char = code[i]
        if char == "\\":
            i += 2
            continue
        if char == "[":
            in_class = True
        elif char == "]":
            in_class = False
        elif char == "/" and not in_class:
            i += 1
            while i < len(code) and code[i].isalpha():
                i += 1
            return i
        i += 1
    return start


def _regex_may_start(before: str) -> bool:
    """Decide from the code in front of a slash whether it starts a regular expression or divides."""
    before = re.sub(r"(?:__COM_\d+__|\s)+$", "", before[-300:])
    if not before:
        return True
    word = re.search(r"[\w$]+$", before)
    if word:
        return word.group(0) in _REGEX_KEYWORDS
    return before[-1] not in ")]}"


def mask_comments_and_strings(code: str) -> Tuple[str, List[str]]:
    """
    Replace strings, templates and regular expressions by `__TOK_n__` and comments by
    `__COM_n__`, so that the patterns below never match inside of them. Each placeholder is
    followed by the line breaks of the text it stands for.
    """
    tokens: List[str] = []
    masked = ""
    i = 0
    plain_from = 0
    while i < len(code):
        char = code[i]
        kind = "TOK"
        end = i
        if char in "'\"":
            end = _skip_quoted(code, i)
        elif char == "`":
            end = _skip_template(code, i)
        elif code.startswith("/*", i):
            kind, end = "COM", _skip_block_comment(code, i)
        elif code.startswith("//", i):
            kind, end = "COM", _skip_line_comment(code, i)
        elif char == "/" and _regex_may_start(masked + code[plain_from:i]):
            end = _skip_regex(code, i)
        if end == i:
            i += 1
            continue
        text = code[i:end]
        masked += code[plain_from:i] + f"__{kind}_{len(tokens)}__" + "\n" * text.count("\n")
        tokens.append(text)
        i = plain_from = end
    return masked + code[plain_from:], tokens


def unmask_tokens(code: str, tokens: List[str]) -> str:
    """Restore masked texts together with exactly the line breaks they contain."""
    def replacer(match: "re.Match[str]") -> str:
        token = tokens[int(match.group(1))]
        return token + match.group(2)[token.count("\n"):]

    return re.sub(r"__(?:TOK|COM)_(\d+)__(\n*)", replacer, code)


def _specifier(placeholder: str, tokens: List[str]) -> str:
    """Return the text of a string literal that stands behind `from` or `import`."""
    return tokens[int(re.findall(r"\d+", placeholder)[0])][1:-1]


def _without_comments(clause: str) -> str:
    return " ".join(re.sub(r"__COM_\d+__", " ", clause).split())


def _parse_named_bindings(clause: str) -> List[Tuple[str, str]]:
    """Parse '{ a, b as c }' into [('a', 'a'), ('b', 'c')]."""
    pairs: List[Tuple[str, str]] = []
    for item in clause.strip().strip("{}").split(","):
        names = re.split(r"\s+as\s+", item.strip())
        if names[0]:
            pairs.append((names[0], names[-1]))
    return pairs


def _keep_lines(replacement: str, original: str) -> str:
    """Give a replacement as many line breaks as the original, so that later lines do not move."""
    comments = " ".join(re.findall(r"__COM_\d+__", original))
    missing = original.count("\n") - replacement.count("\n")
    if comments and missing:
        # A line comment must stay the last thing on its line.
        return f"{replacement} {comments}" + "\n" * missing
    return replacement + "\n" * missing


def _split_top_level(text: str) -> List[str]:
    """Split at commas that are not inside of brackets."""
    parts = [""]
    depth = 0
    for char in text:
        depth += {"(": 1, "[": 1, "{": 1, ")": -1, "]": -1, "}": -1}.get(char, 0)
        if char == "," and depth == 0:
            parts.append("")
        else:
            parts[-1] += char
    return parts


def _pattern_names(pattern: str) -> List[str]:
    """Names that a declaration such as `a`, `{a, b: c = 1}` or `[a, ...b]` introduces."""
    pattern = pattern.strip()
    if pattern[:1] not in ("{", "["):
        name = re.match(r"(?:\.\.\.)?\s*([A-Za-z_$][\w$]*)", pattern)
        return [name.group(1)] if name else []
    names: List[str] = []
    depth = 0
    end = len(pattern)
    for i, char in enumerate(pattern):
        depth += {"{": 1, "[": 1, "}": -1, "]": -1}.get(char, 0)
        if depth == 0:
            end = i
            break
    for part in _split_top_level(pattern[1:end]):
        if pattern[0] == "{" and re.match(r"\s*(?:[\w$]+|\[[^\]]*\])\s*:", part):
            part = part.split(":", 1)[1]
        names.extend(_pattern_names(part))
    return names


def _declared_names(code: str) -> List[str]:
    """Names declared by the text behind `const`, `let` or `var`, up to the end of the statement."""
    depth = 0
    end = len(code)
    for i, char in enumerate(code):
        depth += {"(": 1, "[": 1, "{": 1, ")": -1, "]": -1, "}": -1}.get(char, 0)
        if char == ";" and depth == 0:
            end = i
            break
        if char == "\n" and depth == 0:
            before = re.sub(r"(?:__COM_\d+__|\s)+$", "", code[:i])
            after = re.sub(r"^(?:__COM_\d+__|\s)+", "", code[i:i + 300])
            if before[-1:] not in tuple(",=+-*/%&|^?:<>(") and not re.match(r"[,=+*/%&|^?:<>.(\[]", after):
                end = i
                break
    statement = re.sub(r"__COM_\d+__", " ", code[:end])
    return [name for part in _split_top_level(statement) for name in _pattern_names(part)]


def transpile_esm_to_amd(source: str, module_id: str) -> str:
    """
    Transform a Moodle ES module into a named AMD module while preserving
    1:1 line numbering with `source`.
    """
    masked, tokens = mask_comments_and_strings(source)
    is_module = re.search(r"^[ \t]*(?:import\b\s*[^(.\s]|export\b\s*[\w{*$])", masked, re.MULTILINE)

    # Files in the older define(...) format, also wrapped in a UMD header, only need their name.
    define_call = re.compile(r"(?<![\w$.])(define\s*\(\s*)(?!\s|__TOK_|\))")
    if not is_module and define_call.search(masked):
        return unmask_tokens(define_call.sub(lambda m: f'{m.group(1)}"{module_id}", ', masked), tokens)

    dependencies: List[str] = []
    factory_params: List[str] = []
    export_getters: List[str] = []
    default_export: Optional[str] = None
    uses_dynamic_import = False

    def register_dep(placeholder: str) -> str:
        resolved = resolve_import_specifier(_specifier(placeholder, tokens), module_id)
        if resolved not in dependencies:
            dependencies.append(resolved)
            factory_params.append(f"_dep{len(factory_params)}")
        return factory_params[dependencies.index(resolved)]

    def default_of(param: str) -> str:
        return f"(({param} && {param}.__esModule) ? {param}.default : {param})"

    def add_export(name: str, expression: str) -> None:
        nonlocal default_export
        if name == "default":
            default_export = expression
        else:
            export_getters.append(
                f'Object.defineProperty(exports, "{name}", {{enumerable: true, get: function() {{ return {expression}; }}}});'
            )

    # A statement ends with a semicolon, at the end of the line or before a comment.
    statement_end = r"[ \t]*(?:;|(?=\n|\Z|__COM_))"
    statement_start = r"(?:^|(?<=;))(?P<indent>[ \t]*(?:__COM_\d+__[ \t]*)*)"

    # --- 1. `import` statements ---
    import_pattern = re.compile(
        statement_start + r"import\s*(?:(?P<side_effect>__TOK_\d+__)|(?P<clause>[\w$*{][^;()=]*?)\s*\bfrom\s*(?P<spec>__TOK_\d+__))"
        + statement_end,
        re.MULTILINE,
    )

    def handle_import(match: "re.Match[str]") -> str:
        body = match.group(0)[len(match.group("indent")):]
        if match.group("side_effect"):
            register_dep(match.group("side_effect"))
            return match.group("indent")
        param = register_dep(match.group("spec"))
        code: List[str] = []
        for part in _split_top_level(_without_comments(match.group("clause"))):
            part = part.strip()
            if part.startswith("{"):
                for name, alias in _parse_named_bindings(part):
                    code.append(f"var {alias} = {default_of(param) if name == 'default' else f'{param}.{name}'};")
            elif part.startswith("*"):
                code.append(f"var {part.split()[-1]} = {param};")
            elif part:
                code.append(f"var {part} = {default_of(param)};")
        return match.group("indent") + _keep_lines(" ".join(code), body)

    masked = import_pattern.sub(handle_import, masked)

    # --- 2. `export ... from '...'` ---
    reexport_pattern = re.compile(
        statement_start + r"export\s*(?P<clause>\*(?:\s*as\s+[\w$]+)?|{[^}]*})\s*from\s*(?P<spec>__TOK_\d+__)" + statement_end,
        re.MULTILINE,
    )

    def handle_reexport(match: "re.Match[str]") -> str:
        body = match.group(0)[len(match.group("indent")):]
        param = register_dep(match.group("spec"))
        clause = _without_comments(match.group("clause"))
        if clause == "*":
            export_getters.append(
                f"Object.keys({param}).forEach(function(k) {{ if (k !== 'default' && !(k in exports)) "
                f"{{ Object.defineProperty(exports, k, {{enumerable: true, configurable: true, get: function() {{ return {param}[k]; }}}}); }} }});"
            )
        elif clause.startswith("*"):
            add_export(clause.split()[-1], param)
        else:
            for name, alias in _parse_named_bindings(clause):
                add_export(alias, default_of(param) if name == "default" else f"{param}.{name}")
        return match.group("indent") + _keep_lines("", body)

    masked = reexport_pattern.sub(handle_reexport, masked)

    # --- 3. `export default ...` ---
    default_pattern = re.compile(
        statement_start + r"export\s+default\b(?P<gap>\s*)"
        r"(?P<decl>(?:(?:async\s+)?function\b\s*\*?|class\b)\s*(?P<name>(?!extends\b)[A-Za-z_$][\w$]*)?)?",
        re.MULTILINE,
    )

    def handle_default(match: "re.Match[str]") -> str:
        nonlocal default_export
        declaration = match.group("decl") or ""
        lines = "\n" * match.group("gap").count("\n")
        if match.group("name"):
            # The name stays known to the rest of the module.
            default_export = match.group("name")
            return match.group("indent") + lines + declaration
        default_export = "_defaultExport"
        return f"{match.group('indent')}var _defaultExport = {lines}{declaration}"

    masked = default_pattern.sub(handle_default, masked, count=1)

    # --- 4. Named exports ---
    declaration_pattern = re.compile(
        statement_start + r"export\s+(?P<decl>(?P<kind>const|let|var|class|(?:async\s+)?function\s*\*?)(?=[\s{\[])\s*)",
        re.MULTILINE,
    )

    def handle_declaration(match: "re.Match[str]") -> str:
        rest = match.string[match.end():]
        if match.group("kind") in ("const", "let", "var"):
            names = _declared_names(rest)
        else:
            names = _pattern_names(rest)
        for name in names:
            add_export(name, name)
        return match.group("indent") + match.group("decl")

    masked = declaration_pattern.sub(handle_declaration, masked)

    list_pattern = re.compile(statement_start + r"export\s*(?P<clause>{[^}]*})" + statement_end, re.MULTILINE)

    def handle_list(match: "re.Match[str]") -> str:
        for name, alias in _parse_named_bindings(_without_comments(match.group("clause"))):
            add_export(alias, name)
        return match.group("indent") + _keep_lines("", match.group(0)[len(match.group("indent")):])

    masked = list_pattern.sub(handle_list, masked)

    # --- 5. Dynamic `import(...)` ---
    def handle_dynamic(match: "re.Match[str]") -> str:
        nonlocal uses_dynamic_import
        uses_dynamic_import = True
        if match.group(1):
            tokens.append(f'"{resolve_import_specifier(_specifier(match.group(1), tokens), module_id)}"')
            return f"_dynamicImport(__TOK_{len(tokens) - 1}__"
        return "_dynamicImport("

    masked = re.sub(r"(?<![\w$.])import\s*\(\s*(__TOK_\d+__(?=\s*\)))?", handle_dynamic, masked)

    # --- 6. AMD wrapper on the first and the last line ---
    if export_getters:
        dependencies.insert(0, "exports")
        factory_params.insert(0, "exports")

    names = ", ".join(json.dumps(name) for name in dependencies)
    header = f'define("{module_id}", [{names}], function({", ".join(factory_params)}) {{ "use strict"; '
    if export_getters:
        header += 'Object.defineProperty(exports, "__esModule", {value: true}); ' + " ".join(export_getters) + " "
    if uses_dynamic_import:
        header += (
            "var _dynamicImport = function(name) { return new Promise(function(resolve, reject) "
            "{ window.require([name], resolve, reject); }); }; "
        )

    footer = " });"
    if default_export is not None:
        footer = f" ;return {default_export};{footer}"

    # The closing goes to the last line that has text, so the number of lines stays the same.
    ending = "\n" if masked.endswith("\n") else ""
    lines = masked[:len(masked) - len(ending)].split("\n")
    # A line comment at the very end would swallow the footer.
    last = re.match(r"^(.*?)((?:__COM_\d+__\s*)*)$", lines[-1])
    lines[-1] = f"{last.group(1)}{footer}{' ' if last.group(2) else ''}{last.group(2)}"
    lines[0] = header + lines[0]
    return unmask_tokens("\n".join(lines) + ending, tokens)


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
    """
    Walk up directories to find Moodle's root (containing version.php and lib/moodlelib.php).
    From Moodle 5.1 on this is the folder `public` of the installation.
    """
    current = start_path.resolve()
    if (current / "public" / "lib" / "moodlelib.php").exists():
        return current / "public"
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
    failed = 0
    amd_dirs = discover_amd_dirs(target)
    if not amd_dirs:
        raise SystemExit(f"No amd/src folder found below {target}")
    if args.component and len(amd_dirs) > 1:
        raise SystemExit(f"--component names one plugin, but there are {len(amd_dirs)} amd folders below {target}")
    for amd_dir in amd_dirs:
        try:
            total_built += build_amd_directory(amd_dir, moodle_root, args.component)
        except (OSError, ValueError) as exc:
            logger.error("%s", exc)
            failed += 1

    logger.info("Done. Built %d Moodle AMD module(s).", total_built)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

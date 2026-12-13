# Moodle ES Module to Named AMD Builder

**Author:** [Nexterday](https://github.com/nexterday/)  
**Copyright:** © 2026 [Nexterday]

A zero-dependency Python 3 utility that compiles Moodle ES6 modules (`*/amd/src/**/*.js`) into Moodle-compatible named AMD modules (`*/amd/build/**/*.min.js`) **without Node.js, npm, or Grunt**, while preserving **1:1 line numbers** with the original source files.

---

## Features

- **1:1 Line Number Preservation:** Prepends `define(...)` onto line `1`, appends the factory closing `});` onto the final line, and pads multi-line `import`/`export` declarations with matching newlines so browser stack traces point to the exact line in `amd/src/`.
- **Automatic Frankenstyle Component Resolution:** Detects `core` (`lib/amd/src`), standard plugin types (`mod_`, `block_`, `qtype_`, `format_`, `tool_`, `tiny_`, `atto_`, etc.), subplugins (`assignsubmission_`, `quizaccess_`, etc.), and nested sub-namespaces (`mod_forum/local/...`) via `version.php` or Moodle's directory hierarchy.
- **Moodle Default Export Semantics:** Matches Moodle's Babel plugin (`babel-plugin-add-module-to-define.js`) by returning default exports directly (`return _defaultExport;`) so `$PAGE->requires->js_call_amd()` and RequireJS consumers receive the exported function, class, or object directly.
- **Full ES Module Syntax Coverage:**
  - Default, namespace (`* as`), named (`{ a, b as c }`), mixed, side-effect, and relative (`./`, `../`) imports
  - `export default`, `export const/let/var`, `export function/class`, `export { ... }`, and `export ... from '...'` re-exports
  - Legacy `define([...], ...)` passthrough with automatic module ID injection
- **Built-in Watch Mode (`--watch`):** Polls `amd/src/**/*.js` for edits, incrementally rebuilds modified or newly created files on save, and deletes orphaned `.min.js` files when sources are removed.
- **Zero External Dependencies:** Uses only the Python 3 standard library (`pathlib`, `re`, `argparse`, `logging`, `time`).

---

## Requirements

- **Python 3.8+**

---

## Usage

### Build a single Moodle plugin
```bash
python3 build_moodle_amd.py /path/to/moodle/mod/myplugin
```

### Build a standalone plugin repository (outside a Moodle tree)
```bash
python3 build_moodle_amd.py . --component block_myblock
```

### Build all AMD modules across an entire Moodle installation
```bash
python3 build_moodle_amd.py /path/to/moodle
```

### Watch mode (auto-rebuild on save during development)
```bash
python3 build_moodle_amd.py /path/to/moodle/mod/myplugin --watch
```

---

## CLI Options

| Flag | Description |
| :--- | :--- |
| `target` | Path to Moodle root, a plugin directory, or an `amd/` folder (defaults to current working directory). |
| `-c`, `--component` | Explicit frankenstyle component name (e.g., `mod_myplugin`) when building outside a Moodle directory tree or without `version.php`. |
| `-w`, `--watch` | Watch `amd/src/**/*.js` for changes and rebuild automatically on save. |
| `--interval` | Polling interval in seconds for `--watch` mode (default: `0.5`). |

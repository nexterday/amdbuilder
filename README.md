# Moodle ES Module to Named AMD Builder

**Author:** [Nexterday](https://github.com/nexterday/)  
**Copyright:** © 2026 [Nexterday]

A zero-dependency Python 3 utility that compiles Moodle ES6 modules (`*/amd/src/**/*.js`) into Moodle-compatible named AMD modules (`*/amd/build/**/*.min.js`) **without Node.js, npm, or Grunt**, while preserving **1:1 line numbers** with the original source files.

---

## Features

- **Same line numbers.** Line 40 of the source is line 40 of the build, so an error in the browser console points to the right place in `amd/src`.
- **Names of modules.** The component comes from `version.php`, or from the place of the folder in Moodle. Plugin types and subplugins are read from Moodle's own `components.json` and `subplugins.json`, also in Moodle 5.1 and later with the folder `public`.
- **Exports as in Moodle.** A module with only a default export returns it directly, so `$PAGE->requires->js_call_amd()` finds the function or class. Named exports stay live: other modules see when an exported variable changes.
- **Syntax:** all forms of `import` and `export`, `export * from`, destructured exports, `import()`, and sources without semicolons. Older modules with `define([...], ...)` get their name added.
- **Watch mode** (`--watch`) builds a module when it is saved and deletes the build when the source is deleted.
- **Only the standard library** of Python.

The code is not minified and not translated for old browsers, and there are no source maps. Use it while you write a plugin. For a release, build with Moodle's Grunt: `moodle-plugin-ci grunt` compares the files and accepts only that build.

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

The program ends with exit code 1 when a module could not be built, and names the file.

---

## CLI Options

| Flag | Description |
| :--- | :--- |
| `target` | Path to Moodle root, a plugin directory, or an `amd/` folder (defaults to current working directory). |
| `-c`, `--component` | Explicit frankenstyle component name (e.g., `mod_myplugin`) when building outside a Moodle directory tree or without `version.php`. |
| `-w`, `--watch` | Watch `amd/src/**/*.js` for changes and rebuild automatically on save. |
| `--interval` | Polling interval in seconds for `--watch` mode (default: `0.5`). |

---

## Quality

| What | How much (version 1.1.0) |
| :--- | :--- |
| Unit tests | 15, most of them run the built module in Node.js |
| Comparison with Moodle 5.3 | 815 modules with the same name, dependencies and exports, 0 different |
| Comparison with Moodle 4.5 | 796 modules the same, 0 different |

Four modules in each Moodle need a real browser and were not compared. The comparison looks at what a module offers, not at everything it does. These numbers do not replace a trial with your own plugin. The [test plan](docs/TEST_PLAN.md) says how to repeat the tests.

---

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). The licence is in [LICENSE](LICENSE). Changes are listed in [CHANGELOG.md](CHANGELOG.md).

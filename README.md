# amdbuilder

Builds the JavaScript modules of a Moodle plugin with nothing but Python.

Moodle does not load the JavaScript files that a developer writes. It loads a converted copy, which is normally made with Node.js and
Grunt. This program makes the copy without them, so a change can be tried at once. Each line keeps its number, so an error in the
browser leads to the right line of the source.

It is meant for daily work, not for releases. For a release, use Moodle's own Grunt. Moodle's checks accept only that build.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/figure-1-dark.svg"><img src="docs/images/figure-1-light.svg" width="100%" alt="Figure 1. The build and the source of a module side by side. Both have five lines with the same numbers. The browser reports an error in line 4 of the build, and line 4 of the source is the one to repair."></picture>

*Figure 1. A line has the same number in the source and in the build. The first line of the build is shortened here.*

## Procedure

The program needs Python 3.8 or later and no other package. Copy
[`build_moodle_amd.py`](build_moodle_amd.py) to your computer and give it a folder:

```bash
# One plugin
python3 build_moodle_amd.py /path/to/moodle/mod/myplugin

# The same plugin, built again after each save
python3 build_moodle_amd.py /path/to/moodle/mod/myplugin --watch

# A plugin outside of Moodle
python3 build_moodle_amd.py . --component block_myblock

# All modules of a Moodle
python3 build_moodle_amd.py /path/to/moodle
```

| Option | Meaning |
|:--|:--|
| `target` | Moodle, a plugin or an `amd` folder; the current folder if left out |
| `-c`, `--component` | Full name of the plugin, if there is no `version.php` |
| `-w`, `--watch` | Build again after each save, and delete the build of a deleted file |
| `--interval` | Seconds between two looks at the files, 0.5 if left out |

If a module cannot be built, the program names the file and ends with exit code 1. The other modules are still built.

## Design

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/table-design-dark.svg"><img src="docs/images/table-design-light.svg" width="100%" alt="Keep all line numbers. Reason: Errors point to the source. Cost: The code is not made smaller. Use only the standard library of Python. Reason: Nothing to install or update. Cost: No translation for old browsers. Read plugin types from Moodle&#x27;s own files. Reason: New types and subplugins are known. Cost: Outside of Moodle, the name may have to be given."></picture>

## Scope

All forms of `import` and `export` are supported, also `import()`, `export * from` and code without semicolons. Older modules that
begin with `define` get their name added. Moodle 5.1 and later, with the folder `public`, works as well.

There are no source maps.

## Evidence

Version 1.1.0 was compared with the build that Moodle ships. The comparison covers the name, the dependencies and the exports of
each module.

| Moodle | Same | Different | Left out |
|:--|--:|--:|--:|
| 5.3 | 815 | 0 | 4 |
| 4.5 | 796 | 0 | 4 |

The four modules that were left out need a real browser. The comparison shows what a module offers, not everything it does. In addition, 15 unit tests
pass; most of them run the built module in Node.js. The [test plan](docs/TEST_PLAN.md) says how to repeat all this.

Further reading: [changes](CHANGELOG.md), [contributing](CONTRIBUTING.md), [security policy](SECURITY.md).

## Colophon

| Checks on `main` | Version | Python | Licence |
|:--|:--|:--|:--|
| [![Result of the latest checks](https://img.shields.io/github/actions/workflow/status/nexterday/amdbuilder/ci.yml?branch=main&style=flat-square&label=&color=57534c)](https://github.com/nexterday/amdbuilder/actions/workflows/ci.yml) | 1.1.0 | 3.8 or later | [GNU GPL v3](LICENSE) |

Copyright 2026 [Nexterday](https://github.com/nexterday).

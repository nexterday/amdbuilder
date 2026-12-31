# amdbuilder

Builds the JavaScript modules of a Moodle plugin with nothing but Python.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/overview-dark.svg"><img src="docs/images/overview-light.svg" width="100%" alt="Two ways to build the JavaScript of a Moodle plugin. The usual way needs Node.js, the packages of Moodle and Grunt. With amdbuilder, Python and one file are enough."></picture>

It is made for people who write Moodle plugins. Moodle does not load the JavaScript files that a developer writes. It loads a converted
copy, the build, from the folder `amd/build`. This program makes that copy.

Copy [`build_moodle_amd.py`](build_moodle_amd.py) to your computer and give it a folder:

```bash
# One plugin
python3 build_moodle_amd.py /path/to/moodle/mod/myplugin

# The same plugin, built again after each save
python3 build_moodle_amd.py /path/to/moodle/mod/myplugin --watch
```

**It is meant for daily work, not for releases.** Moodle's checks accept only the build of Moodle's own Grunt.

## What happens when ...

Three cases. Source and build are drawn with the same five lines.

### ... I save a file?

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/scene-save-dark.svg"><img src="docs/images/scene-save-light.svg" width="100%" alt="Three steps. You change line 4 of the source and save it. The program sees the change and builds the file again, so line 4 of the build is new too. You reload the page in the browser and the new code runs."></picture>

**You:** start the program once with `--watch`. If you delete a file, its build is deleted too.

### ... the browser reports an error?

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/scene-error-dark.svg"><img src="docs/images/scene-error-light.svg" width="100%" alt="Three steps. The browser reports an error in line 4 of the build. The build and the source have the same line numbers. So you repair line 4 of the source."></picture>

**You:** look at the same line of your own file. The program does not check your code, so a typing mistake shows up here.

### ... the plugin is ready for a release?

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/scene-release-dark.svg"><img src="docs/images/scene-release-light.svg" width="100%" alt="Three steps. During the work the build comes from amdbuilder. Before a release you run Grunt, the build tool of Moodle, once. The checks of Moodle accept this build."></picture>

**You:** run Grunt once, on your computer or on a build server, and publish that build.

## What it cannot do

- It does not make the code smaller, and does not translate it for old browsers.
- There are no source maps.
- It does not find mistakes in your code.

All forms of `import` and `export` are supported, also `import()`, `export * from` and code without semicolons. Older modules that
begin with `define` get their name added. Moodle 5.1 and later, with the folder `public`, works as well.

## Set it up

1. You need Python 3.8 or later and no other package.
2. While you work, turn off *Cache Javascript* in the settings of your test site. Otherwise the browser may get the old build.
3. Give the program a folder. Besides the two commands at the top, these are possible:

```bash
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

If a plugin cannot be built, for example because its name is unknown, the program says so and ends with exit code 1. The other plugins
are still built.

## Evidence

Version 1.1.0 was compared with the build that Moodle ships. The comparison covers the name, the dependencies and the exports of
each module.

| Moodle | Same | Different | Left out |
|:--|--:|--:|--:|
| 5.3 | 815 | 0 | 4 |
| 4.5 | 796 | 0 | 4 |

The four modules that were left out need a real browser. The comparison shows what a module offers, not everything it does. In addition, 15 unit tests
pass; most of them run the built module in Node.js. The [test plan](docs/TEST_PLAN.md) says how to repeat all this.

Further reading: [design decisions](docs/design.md), [changes](CHANGELOG.md), [contributing](CONTRIBUTING.md),
[security policy](SECURITY.md).

## Colophon

| Checks on `main` | Version | Python | Licence |
|:--|:--|:--|:--|
| [![Result of the latest checks](https://img.shields.io/github/actions/workflow/status/nexterday/amdbuilder/ci.yml?branch=main&style=flat-square&label=&color=57534c)](https://github.com/nexterday/amdbuilder/actions/workflows/ci.yml) | 1.1.0 | 3.8 or later | [GNU GPL v3](LICENSE) |

Copyright 2026 [Nexterday](https://github.com/nexterday).

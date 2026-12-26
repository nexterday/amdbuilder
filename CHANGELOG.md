# Changelog

## 1.1.0 - 2026-12-26

The first version was tried on a whole Moodle and did not pass: many modules of Moodle came out broken.

- All modules of Moodle 4.5 and 5.3 now have the same name, dependencies and exports as with Moodle's own build.
- Exports stay live: a module sees when an exported variable changes later, and modules that import each other work.
- Strings, templates, comments and regular expressions that look like code are left alone.
- `export * from`, `export * as`, destructured exports, `import()`, and sources without semicolons.
- Moodle 5.1 and later, with the folder `public`. Plugin types and subplugins are read from `components.json` and `subplugins.json`.
- A module that cannot be built is named, the others are built, and the program ends with exit code 1. A folder without
  modules and a wrong `--component` are errors too.
- Tests, a comparison with the build of Moodle, and project documents.

## 1.0.0

First version.

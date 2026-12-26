# Test plan

Tester: ______  Date: ______  Commit: ______  Python: ______  Moodle: ______  Browser: ______  System: ______

## Setup

- Python 3.8 or later
- Node.js 18 or later, only for the tests
- A clean checkout of Moodle, and for the cases in the browser a running site

```bash
git clone --depth 1 --branch MOODLE_503_STABLE https://github.com/moodle/moodle.git ../moodle503
cp -R ../moodle503 ../moodle503-build
```

The commands below run in the folder of this project. The build overwrites files in `amd/build`, so work on the copy.

## Automatic tests

| What | Command | Passed when |
| :--- | :--- | :--- |
| All forms of import and export | `python3 -m unittest discover -s tests` | `OK` |
| One test | `python3 -m unittest tests.test_build -k reexports` | `OK` |
| A whole Moodle | `tests/compare_with_moodle.sh ../moodle503` | 0 different |

## Short round

- [ ] TP-01 `python3 build_moodle_amd.py --help` lists the options.
- [ ] TP-02 `python3 build_moodle_amd.py ../moodle503-build/public/mod/forum` builds the modules of the forum. In
  `amd/build/discussion.min.js`, `define("mod_forum/discussion"` stands below the comment with the licence.
- [ ] TP-03 `wc -l` gives the same number for `amd/src/discussion.js` and `amd/build/discussion.min.js`.
- [ ] TP-04 `python3 build_moodle_amd.py ../moodle503-build` builds everything in a few seconds, without a warning.
- [ ] TP-05 A folder without modules: a message, and `echo $?` gives 1.

## Names of modules

- [ ] TP-10 A plugin outside of Moodle with a `version.php`: the name comes from `$plugin->component`.
- [ ] TP-11 The same without `version.php`: the program says that the component is unknown. With
  `--component block_example` it builds.
- [ ] TP-12 `--component` together with a folder that holds several plugins is refused.
- [ ] TP-13 A subplugin, for example `mod/assign/submission/file`, gets `assignsubmission_file`.
- [ ] TP-14 A module in a subfolder, `amd/src/local/list/view.js`, gets the name `<component>/local/list/view`.

## Faulty input

- [ ] TP-20 One plugin in a folder of several has an unknown type. The others are built, this one is named, exit code 1.
- [ ] TP-21 A string, a comment and a regular expression contain `import x from 'y'`. They are unchanged in the build.

## Watch mode

- [ ] TP-30 Start with `--watch` and save a module. The build is new within a second.
- [ ] TP-31 Add a module. It is built. Delete it. Its build is deleted, the others stay.
- [ ] TP-32 Ctrl+C ends the program without an error text.

## Real test

A whole site has to work with modules that were built here.

1. Install Moodle from the copy and build all modules (TP-04). Purge the caches.
2. Open the site with the browser console visible.
3. As a teacher: switch editing on, add a page, move an activity, open the question bank, open the gradebook.
4. As a student: write in a forum, answer a quiz with drag and drop, send a message, open the calendar.
5. No page may report an error of a module, and no spinner may stay.
6. Put `throw new Error('here')` into line 30 of any module, build, and open the page. The console names line 30.

## Figures

| Version | Moodle | Same | Different | Need a browser |
| :--- | :--- | :--- | :--- | :--- |
| 1.1.0 | 5.3 | 815 | 0 | 4 |
| 1.1.0 | 4.5 | 796 | 0 | 4 |

## Tracing a problem

- "No define call for ..." in the console: the `define` in the build shows the name that the module got.
- A module is `undefined` or a function is missing: compare with `tests/compare_with_moodle.sh`. It names what differs.
- The old code still runs: purge the caches of Moodle, or set `$CFG->cachejs = false` while developing.
- A report needs the shortest module that shows the problem, the built file, and the versions of Python and Moodle.

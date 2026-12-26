# Contributing

This is a spare-time project, so an answer can take a while.

The most useful contribution is the shortest module that is built wrongly, together with what Moodle's own Grunt makes
of it.

```bash
python3 -m unittest discover -s tests
tests/compare_with_moodle.sh /path/to/a/clean/checkout/of/moodle
```

The second command needs Node.js, because it loads the modules. It builds all modules of a Moodle and compares names,
dependencies and exports with the build that Moodle ships. The [test plan](docs/TEST_PLAN.md) lists what to try by hand.

- Only the standard library of Python, 3.8 or later.
- Line 40 of the source stays line 40 of the build.
- A module that cannot be built has to end the program with an error, never with a broken file.

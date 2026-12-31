# Design decisions

| Decision | Reason | Cost |
|:--|:--|:--|
| Keep all line numbers | Errors point to the source | The code is not made smaller |
| Use only the standard library of Python | Nothing to install or update | No translation for old browsers |
| Read plugin types from Moodle's own files | New types and subplugins are known | Outside of Moodle, the name may have to be given |

The name of a plugin is taken from its `version.php`, then from its place in Moodle, then from the name of its folder. The option
`--component` replaces all three.

To keep the line numbers, the program writes everything it has to add into the first and the last line of a module. An `import` over
several lines becomes one line and leaves empty lines behind.

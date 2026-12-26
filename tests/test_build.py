"""Tests of build_moodle_amd.py. They run the built modules with Node, which has to be installed."""
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "build_moodle_amd.py"
sys.path.insert(0, str(ROOT))

import build_moodle_amd as builder  # noqa: E402

# Loads one built module with the dependencies given as JSON and prints what it defines.
LOADER = """
const [code, given, expression] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const window = {require: (names, done) => done(names[0])};
const define = async (id, deps, factory) => {
    const exports = {};
    const made = Object.fromEntries(Object.entries(given).map(([k, v]) => [k, eval('(' + v + ')')]));
    const result = factory(...deps.map(d => d === 'exports' ? exports : made[d]));
    const module = result === undefined ? exports : result;
    const value = await eval(expression);
    console.log(JSON.stringify({id, deps: deps.filter(d => d !== 'exports'), value}));
};
define.amd = {};
eval(code);
"""


def run(source, expression, given=None, module_id="mod_demo/local/part"):
    code = builder.transpile_esm_to_amd(source, module_id)
    assert source.count("\n") == code.count("\n"), f"lines moved:\n{code}"
    result = subprocess.run(["node", "-e", LOADER], input=json.dumps([code, given or {}, expression]),
                            capture_output=True, text=True, timeout=20)
    if result.returncode or not result.stdout:
        raise AssertionError(f"{result.stderr}\n{code}")
    return json.loads(result.stdout)


class ModuleTest(unittest.TestCase):
    def test_default_function(self):
        out = run("export default function init(a) {\n    return a + 1;\n}\n", "module(2)")
        self.assertEqual(3, out["value"])
        self.assertEqual("mod_demo/local/part", out["id"])

    def test_named_exports(self):
        source = "export const a = 1, b = 2;\nexport let {c, d: [e]} = {c: 3, d: [4]};\nconst f = 5;\n" \
                 "export {f as g};\nexport async function h() {\n    return 6;\n}\nexport class I {}\n"
        self.assertEqual([1, 2, 3, 4, 5, 6, "function"],
                         run(source, "(async() => [module.a, module.b, module.c, module.e, module.g, await module.h(), "
                                     "typeof module.I])()")["value"])

    def test_export_stays_live(self):
        source = "export let count = 0;\nexport const add = () => {\n    count++;\n};\n"
        self.assertEqual(1, run(source, "(module.add(), module.count)")["value"])

    def test_imports(self):
        source = "import $, {one as two} from 'jquery';\nimport * as Str from 'core/str';\nimport {\n    three,\n" \
                 "} from './near';\nimport 'core/quiet';\nimport Up from '../up';\nexport const all = [$, two, Str.x, three, Up];\n"
        given = {"jquery": "{__esModule: true, default: 'd', one: 1}", "core/str": "{x: 'x'}",
                 "mod_demo/local/near": "{three: 3}", "core/quiet": "0", "mod_demo/up": "'plain'"}
        out = run(source, "module.all", given)
        self.assertEqual(["d", 1, "x", 3, "plain"], out["value"])
        self.assertEqual(list(given), out["deps"])

    def test_reexports(self):
        source = "export {a, b as c} from 'x/one';\nexport * from 'x/two';\nexport {default as d} from 'x/three';\n"
        given = {"x/one": "{a: 1, b: 2}", "x/two": "{e: 3, default: 4}", "x/three": "5"}
        self.assertEqual([1, 2, 5, 3, None], run(source, "[module.a, module.c, module.d, module.e, module.default]", given)["value"])

    def test_dynamic_import(self):
        source = "export const load = () => import('./other');\n"
        self.assertEqual("mod_demo/local/other", run(source, "module.load()")["value"])

    def test_text_that_looks_like_code(self):
        source = "// It's an import x from 'y'; comment\n/* export default 1;\n */\nconst a = 'export const z = 1;';\n" \
                 "const b = `import q from 'r';\n${[1, 2].map((x) => `<${x}>`).join('')}\n`;\nconst c = /['\"`/]\\//g;\n" \
                 "const d = 8 / 2 / 2; // 'open\nexport const all = [a, b, 'x\"/'.replace(c, ''), d];\n"
        self.assertEqual(["export const z = 1;", "import q from 'r';\n<1><2>\n", "x", 2],
                         run(source, "module.all")["value"])

    def test_comment_at_the_end(self):
        self.assertEqual(1, run("export const a = 1; // last", "module.a")["value"])
        self.assertEqual(1, run("export const a = 1;\n// last\n", "module.a")["value"])

    def test_without_semicolons(self):
        source = "import a from 'x/a'\nexport const b = a\nexport const c = [\n    1,\n]\n"
        self.assertEqual([7, [1]], run(source, "[module.b, module.c]", {"x/a": "7"})["value"])

    def test_older_format(self):
        self.assertEqual(2, run("define(['x/a'], function(a) {\n    return a * 2;\n});\n", "module", {"x/a": "1"})["value"])
        code = builder.transpile_esm_to_amd("define(['a'], function(a) {});\n", "block_x/y")
        self.assertEqual("define(\"block_x/y\", ['a'], function(a) {});\n", code)


class FolderTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name).resolve()

    def write(self, name, text=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def build(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, timeout=30)

    def first(self, name):
        return (self.root / name).read_text(encoding="utf-8").split(",")[0]

    def moodle(self, public):
        base = "public/" if public else ""
        self.write(base + "version.php")
        self.write(base + "lib/moodlelib.php")
        self.write("lib/components.json", json.dumps({
            "subsystems": {"admin": base + "admin", "access": None, "backup": base + "backup/util/ui"},
            "plugintypes": {"mod": base + "mod", "tool": base + "admin/tool"}}))
        self.write(base + "mod/quiz/db/subplugins.json", json.dumps({"subplugintypes": {"quizaccess": "accessrule"}}))
        folders = {"lib": "core", "admin": "core_admin", "backup/util/ui": "core_backup", "mod/quiz": "mod_quiz",
                   "admin/tool/lp": "tool_lp", "mod/quiz/accessrule/seb": "quizaccess_seb"}
        for folder in folders:
            self.write(f"{base}{folder}/amd/src/deep/one.js", "export const a = 1;\n")
        return base, folders

    def test_whole_moodle(self):
        for public in (False, True):
            with self.subTest(public=public):
                self.setUp()
                base, folders = self.moodle(public)
                result = self.build(self.root)
                self.assertEqual(0, result.returncode, result.stderr)
                for folder, component in folders.items():
                    self.assertEqual(f'define("{component}/deep/one"', self.first(f"{base}{folder}/amd/build/deep/one.min.js"))

    def test_component_of_a_plugin(self):
        self.write("checkout/amd/src/a.js", "export default 1;\n")
        self.assertEqual(1, self.build(self.root / "checkout").returncode)
        self.assertEqual(0, self.build(self.root / "checkout", "--component", "block_x").returncode)
        self.assertEqual('define("block_x/a"', self.first("checkout/amd/build/a.min.js"))
        self.write("checkout/version.php", "<?php\n$plugin->component = 'local_y';\n")
        self.assertEqual(0, self.build(self.root / "checkout").returncode)
        self.assertEqual('define("local_y/a"', self.first("checkout/amd/build/a.min.js"))

    def test_one_unknown_folder_does_not_stop_the_others(self):
        self.write("a/amd/src/a.js", "export default 1;\n")
        self.write("local_b/amd/src/b.js", "export default 1;\n")
        result = self.build(self.root)
        self.assertEqual(1, result.returncode)
        self.assertIn("Could not determine Moodle component", result.stderr)
        self.assertEqual('define("local_b/b"', self.first("local_b/amd/build/b.min.js"))

    def test_wrong_use(self):
        self.assertIn("No amd/src folder", self.build(self.root).stderr)
        self.assertIn("does not exist", self.build(self.root / "none").stderr)
        self.write("local_a/amd/src/a.js")
        self.write("local_b/amd/src/b.js")
        self.assertIn("names one plugin", self.build(self.root, "-c", "local_a").stderr)

    def test_watch(self):
        source = self.write("local_w/amd/src/a.js", "export const a = 1;\n")
        built = self.root / "local_w/amd/build/a.min.js"
        process = subprocess.Popen([sys.executable, str(SCRIPT), str(self.root / "local_w"), "--watch", "--interval", "0.05"],
                                   stderr=subprocess.DEVNULL)
        try:
            self.wait(built.exists)
            time.sleep(0.05)
            source.write_text("export const later = 1;\n", encoding="utf-8")
            self.wait(lambda: "later" in built.read_text(encoding="utf-8"))
            source.unlink()
            self.wait(lambda: not built.exists())
        finally:
            process.terminate()
            process.wait(10)

    def wait(self, condition):
        end = time.time() + 10
        while not condition():
            self.assertLess(time.time(), end, "nothing happened")
            time.sleep(0.05)


if __name__ == "__main__":
    unittest.main()

// Compares two builds of the same Moodle: node compare.js <folder of this build> <folder of Moodle's own build>
// Each module of both is loaded with stand-ins for everything it depends on. Name, dependencies and exports have to be equal.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

process.on('unhandledRejection', () => {});
const [, , mine, reference] = process.argv;

const find = folder => fs.readdirSync(folder, {withFileTypes: true}).flatMap(entry => {
    const file = path.join(folder, entry.name);
    return entry.isDirectory() ? find(file) : (/amd\/build\/.*\.min\.js$/.test(file) ? [path.relative(reference, file)] : []);
});

// Answers every property, call and `new` with another stand-in.
const standIn = name => new Proxy(function() {}, {
    get(target, key) {
        if (key === Symbol.toPrimitive) {
            return () => name;
        }
        if (key === Symbol.iterator) {
            return function*() {};
        }
        if (key === '__esModule') {
            return false;
        }
        if (key === 'prototype') {
            return target.prototype;
        }
        return key === 'then' || typeof key === 'symbol' ? undefined : standIn(`${name}.${key}`);
    },
    apply: () => standIn(`${name}()`),
    construct: () => standIn(`new ${name}`),
    has: () => true,
    set: () => true,
});

const load = file => {
    const defined = [];
    const define = (...args) => defined.push(args);
    define.amd = {};
    const context = {define, console, TextEncoder, TextDecoder, URL, URLSearchParams};
    for (const name of ['window', 'document', 'M', 'Y', 'YUI', '$', 'jQuery', 'require', 'navigator', 'localStorage', 'sessionStorage',
        'location', 'customElements', 'fetch', 'CSS', 'crypto', 'performance', 'history', 'getComputedStyle', 'matchMedia']) {
        context[name] = standIn(name);
    }
    for (const name of ['HTMLElement', 'Event', 'CustomEvent', 'Element', 'Node', 'IntersectionObserver', 'MutationObserver',
        'ResizeObserver', 'FormData', 'File', 'Blob', 'Worker', 'XMLHttpRequest', 'DOMParser', 'Image']) {
        context[name] = class {};
    }
    for (const name of ['setTimeout', 'setInterval', 'clearTimeout', 'requestAnimationFrame']) {
        context[name] = () => {};
    }
    context.requirejs = context.require;
    context.self = context.window;
    context.global = context;
    try {
        vm.runInNewContext(fs.readFileSync(file, 'utf8'), context, {filename: file, timeout: 5000});
    } catch (error) {
        return {error: `does not load: ${error.message}`};
    }
    let [id, needs, factory] = defined.find(args => typeof args[0] === 'string') ?? [];
    if (!id) {
        return {error: 'has no named define'};
    }
    if (!Array.isArray(needs)) {
        [needs, factory] = [[], needs];
    }
    const exports = {};
    let module;
    try {
        module = typeof factory !== 'function' ? factory
            : factory(...needs.map(need => ({exports, require: context.require})[need] ?? standIn(need)));
    } catch (error) {
        return {error: `does not run: ${error.message}`};
    }
    module = module === undefined && needs.includes('exports') ? exports : module;
    const hidden = ['length', 'name', 'prototype', 'arguments', 'caller', '__esModule'];
    const names = module && ['object', 'function'].includes(typeof module)
        ? Object.getOwnPropertyNames(module).filter(name => !hidden.includes(name)).sort() : [];
    needs = needs.filter(need => need !== 'exports')
        .map(need => need.startsWith('.') ? path.posix.join(path.posix.dirname(id), need) : need);
    return {id, needs: [...new Set(needs)].sort().join(), exports: `${typeof module} {${names}}`};
};

let same = 0;
let skipped = 0;
const wrong = [];
for (const file of find(reference)) {
    if (!fs.existsSync(path.join(reference, file.replace('amd/build', 'amd/src').replace('.min.js', '.js')))) {
        continue;
    }
    if (!fs.existsSync(path.join(mine, file))) {
        wrong.push(`${file} is missing`);
        continue;
    }
    const [a, b] = [load(path.join(mine, file)), load(path.join(reference, file))];
    if (a.error?.startsWith('does not load') || a.error && !b.error) {
        wrong.push(`${file} ${a.error}`);
    } else if (b.error) {
        skipped++;
    } else {
        const key = ['id', 'needs', 'exports'].find(name => a[name] !== b[name]);
        key ? wrong.push(`${file} ${key}: ${a[key]} instead of ${b[key]}`) : same++;
    }
}
wrong.forEach(line => console.log(line.slice(0, 400)));
console.log(`${same} equal, ${wrong.length} different, ${skipped} need a real browser`);
process.exit(wrong.length || !same ? 1 : 0);

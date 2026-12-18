// Nomi usati ma mai dichiarati in ogni file del frontend (Vite compila lo stesso e la pagina si rompe solo quando si apre).
import { createRequire } from 'module'; import fs from 'fs'; import path from 'path'
import { fileURLToPath } from 'url'
const F = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); const req = createRequire(F + '/package.json')
const babel = req('@babel/core'); const traverse = req('@babel/traverse').default || req('@babel/traverse')
const OK = new Set(['undefined','NaN','Infinity','arguments','globalThis',...Object.getOwnPropertyNames(globalThis),'window','document','localStorage','sessionStorage','navigator','location','history','alert','confirm','prompt','requestAnimationFrame','cancelAnimationFrame','IntersectionObserver','ResizeObserver','MutationObserver','FileReader','Image','HTMLElement','HTMLInputElement','CSS','getComputedStyle','matchMedia','innerWidth','innerHeight','XMLSerializer','DOMParser','KeyboardEvent','CustomEvent','Node','Element'])
let n = 0
let errori = 0
const dillo = (p, nome) => { errori += 1; console.error(`${path.relative(F, p)}: «${nome}» è usato ma non è definito`) }
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).forEach((e) => { const p = path.join(d, e.name); if (e.isDirectory()) return walk(p); if (!/\.jsx?$/.test(e.name)) return
  const ast = babel.parseSync(fs.readFileSync(p, 'utf8'), { filename: p, configFile: false, babelrc: false, parserOpts: { plugins: ['jsx'] } }); n++
  traverse(ast, { Program(q) { for (const g of Object.keys(q.scope.globals)) if (!OK.has(g)) dillo(p, g) }, JSXOpeningElement(q) { const t = q.node.name; const id = t.type === 'JSXMemberExpression' ? t.object.name : t.name; if (/^[A-Z]/.test(id) && !q.scope.hasBinding(id)) dillo(p, id) } }) })
walk(F + '/src'); console.log(`${n} file letti, ${errori} nomi non definiti`)
process.exit(errori ? 1 : 0)

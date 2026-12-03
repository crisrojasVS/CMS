// Copia las tipografías a public/ para que el sitio generado no dependa de terceros.
import { copyFileSync, mkdirSync } from 'node:fs'

const FILES = [
  ['inter', 'inter-latin-400-normal.woff2'],
  ['inter', 'inter-latin-600-normal.woff2'],
  ['space-grotesk', 'space-grotesk-latin-700-normal.woff2'],
]
const target = new URL('../public/fonts/', import.meta.url)
mkdirSync(target, { recursive: true })
for (const [family, file] of FILES) {
  copyFileSync(new URL(`../node_modules/@fontsource/${family}/files/${file}`, import.meta.url), new URL(file, target))
}

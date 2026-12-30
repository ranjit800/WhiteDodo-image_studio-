import { readdir, readFile, stat, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { join } from 'node:path'

const distDir = fileURLToPath(new URL('../dist', import.meta.url))
const textExtensions = new Set([
  '.css',
  '.html',
  '.js',
  '.json',
  '.map',
  '.mjs',
  '.svg',
])
const textFileNames = new Set(['.htaccess'])

function extensionOf(path) {
  const dotIndex = path.lastIndexOf('.')
  return dotIndex === -1 ? '' : path.slice(dotIndex)
}

function unicodeEscape(codePoint) {
  if (codePoint <= 0xffff) {
    return `\\u${codePoint.toString(16).padStart(4, '0')}`
  }

  const normalized = codePoint - 0x10000
  const high = 0xd800 + (normalized >> 10)
  const low = 0xdc00 + (normalized & 0x3ff)
  return unicodeEscape(high) + unicodeEscape(low)
}

function htmlEntity(codePoint) {
  return `&#x${codePoint.toString(16)};`
}

function cssEscape(codePoint) {
  return `\\${codePoint.toString(16)} `
}

function escapeText(content, path) {
  const extension = extensionOf(path)
  const escape =
    extension === '.css'
      ? cssEscape
      : extension === '.html' || extension === '.svg'
        ? htmlEntity
        : unicodeEscape

  let changed = false
  const escaped = content.replace(/[^\x00-\x7f]/gu, (value) => {
    changed = true
    return escape(value.codePointAt(0))
  })

  return changed ? escaped : content
}

async function sanitize(path) {
  const info = await stat(path)
  if (info.isDirectory()) {
    const entries = await readdir(path)
    await Promise.all(entries.map((entry) => sanitize(join(path, entry))))
    return
  }

  const name = path.split(/[\\/]/).pop()
  const extension = extensionOf(path)
  if (!textExtensions.has(extension) && !textFileNames.has(name)) return

  const content = await readFile(path, 'utf8')
  const escaped = escapeText(content, path)
  if (escaped !== content) {
    await writeFile(path, escaped, 'utf8')
  }
}

await sanitize(distDir)

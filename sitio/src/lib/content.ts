import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { marked } from 'marked'
import sanitizeHtml from 'sanitize-html'

export interface Category {
  id: number
  name: string
  slug: string
}
export interface Post {
  id: number
  title: string
  slug: string
  summary: string
  content: string
  cover_image_url: string | null
  category: Category | null
  tags: string[]
  author: { name: string }
  published_at: string | null
}
export interface Landing {
  site_name: string
  nav: { label: string; url: string }[]
  hero: { visible: boolean; badge: string; title: string; subtitle: string; search_placeholder: string; image_url: string }
  latest: { visible: boolean; title: string; limit: number }
  featured: { visible: boolean; title: string; post_ids: number[] }
  categories: { visible: boolean; title: string }
  about: { visible: boolean; title: string; text: string; image_url: string }
  footer_text: string
  theme: { primary_color: string; secondary_color: string }
}
export interface Content {
  app_url: string
  api_url?: string
  landing: Landing
  categories: Category[]
  posts: Post[]
}

// El Builder indica en CONTENT_FILE qué contenido envió el CMS.
const file = resolve(process.env.CONTENT_FILE || 'content.example.json')
export const content: Content = JSON.parse(readFileSync(file, 'utf-8'))
export const { landing, posts, categories } = content
export const appUrl = content.app_url.replace(/\/$/, '')

export const apiUrl = (content.api_url ?? '').replace(/\/$/, '')

/** Convierte un enlace del menú en relativo para que funcione en la vista previa y en Vercel. */
export const link = (root: string, url: string) => (url.startsWith('/') ? root + url.slice(1) : url)

/** Markdown a HTML sin scripts ni atributos peligrosos: parte del contenido lo escriben usuarios. */
export function renderMarkdown(text: string) {
  return sanitizeHtml(marked.parse(text, { async: false }), {
    allowedTags: [...sanitizeHtml.defaults.allowedTags, 'img', 'del'],
    allowedAttributes: { a: ['href', 'title'], img: ['src', 'alt', 'title'], code: ['class'], ol: ['start'] },
    allowedSchemes: ['http', 'https', 'mailto'],
    allowProtocolRelative: false,
  })
}

const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
export function shortDate(iso: string | null) {
  if (!iso) return ''
  const date = new Date(iso)
  return `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}`
}
export const readingTime = (text: string) => `${Math.max(1, Math.round(text.split(/\s+/).length / 200))} min de lectura`

/** Texto en minúsculas y sin acentos para el buscador. */
export const searchable = (post: Post) =>
  [post.title, post.summary, post.category?.name ?? '', post.tags.join(' '), post.content]
    .join(' ')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()

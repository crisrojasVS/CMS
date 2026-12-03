// Filtra las guías en el navegador (el sitio es estático).
const input = document.getElementById('q')
const cards = [...document.querySelectorAll('[data-search]')]
const nothing = document.getElementById('nothing')
const clean = (text) => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

function filter() {
  const words = clean(input.value).split(/\s+/).filter(Boolean)
  let shown = 0
  for (const card of cards) {
    const match = words.every((word) => card.dataset.search.includes(word))
    card.hidden = !match
    if (match) shown++
  }
  nothing.hidden = shown > 0 || cards.length === 0
}

input.value = new URLSearchParams(location.search).get('q') ?? ''
input.addEventListener('input', filter)
filter()

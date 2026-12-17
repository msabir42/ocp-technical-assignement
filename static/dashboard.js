const $ = selector => document.querySelector(selector)
const theme = document.documentElement.dataset
function applyTheme(value) {
  theme.theme = value
  $('#theme').textContent = value === 'dark' ? '☀ Light' : '☾ Dark'
  localStorage.setItem('theme', value)
}
applyTheme(theme.theme)
$('#theme').onclick = () => applyTheme(theme.theme === 'dark' ? 'light' : 'dark')

function clock() {
  $('time').textContent = new Date().toISOString().slice(11,19) + ' UTC'
}
clock()
setInterval(clock, 1000)

function plot() {
  const chart = $('#plot')
  if (!chart) return
  const days = JSON.parse(chart.dataset.days)
  const width = Math.max(250,chart.clientWidth)
  const max = Math.ceil(Math.max(...days.map(d => d.count))/4)*4
  const x = i => 28 + i*(width-50)/(days.length-1)
  const y = n => 185 - 160*n/max
  const line = days.map((d,i) => x(i)+','+y(d.count)).join(' ')
  let svg = '<defs><linearGradient id="fade" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".32"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>'
  for (let i=0; i<=4; i++) {
    const n = max*i/4
    svg += `<path d="M28 ${y(n)} H${width-22}" stroke="var(--line)" stroke-dasharray="4 3"/><text x="0" y="${y(n)+4}">${n}</text>`
  }
  svg += `<polygon points="28,185 ${line} ${width-22},185" fill="url(#fade)"/><polyline points="${line}" stroke="currentColor" stroke-width="2.5" fill="none"/>`
  days.forEach((d,i) => {
    const label = d.date + ': ' + d.count + ' articles'
    svg += `<circle cx="${x(i)}" cy="${y(d.count)}" r="3.5"><title>${label}</title></circle>`
    if (i===13 || (i<12 && i%(width<500 ? 5 : 2)===0))
      svg += `<text x="${x(i)}" y="211" text-anchor="middle">${d.date}</text>`
  })
  chart.innerHTML = `<svg role="img" aria-label="Articles by publication date" viewBox="0 0 ${width} 224">${svg}</svg>`
}
window.addEventListener('resize', plot)

const titles = {overview:'Market overview', signals:'Market signals', articles:'Article library', search:'Semantic search'}
const articles = [...document.querySelectorAll('#articles tbody tr')]
const signals = [...document.querySelectorAll('#signals tbody tr')]
let page, sample = false, matches = null

function render() {
  const topic = $('#topic').value
  const source = $('#source').value
  const priority = $('#priority').value
  let count = 0
  if (page === 'signals') {
    $('#sectionTitle').textContent = sample ? 'Sample signals · fictional' : 'Procurement signals'
    $('#preview').textContent = sample ? 'Show saved signals' : 'Preview sample signals'
    for (const row of signals) {
      row.hidden = row.hasAttribute('data-sample') !== sample ||
        (topic && !row.dataset.topics.split(' ').includes(topic)) ||
        (priority && row.dataset.priority !== priority)
      if (!row.hidden) count++
    }
  } else {
    const searching = page === 'search'
    const body = $('#articles tbody')
    const rows = searching ? (matches || []) : articles
    body.replaceChildren()
    for (const row of rows) {
      if (topic && row.dataset.topic !== topic) continue
      if (source && row.dataset.source !== source) continue
      if (page === 'overview' && count === 10) break
      row.lastElementChild.textContent = searching ? row.dataset.match : row.dataset.score
      body.append(row)
      count++
    }
  }
  let message = count ? count + ' shown' : 'No matches. Try changing filters.'
  if (page === 'signals' && !sample && !signals.some(r => !r.hasAttribute('data-sample')))
    message = 'No signals saved yet. Preview fictional examples to explore the layout.'
  if (page === 'search' && matches === null) message = 'Search titles and summaries by meaning in any supported language.'
  $('#status').textContent = message
}

function navigate() {
  const hash = location.hash.slice(1)
  page = Object.hasOwn(titles,hash) ? hash : 'overview'
  document.querySelectorAll('nav a').forEach(a => {
    const active = a.hash === '#' + page
    a.classList.toggle('active', active)
    if (active) a.setAttribute('aria-current', 'page')
    else a.removeAttribute('aria-current')
  })
  $('h1').textContent = titles[page]
  $('#overview').hidden = page !== 'overview'
  $('#all').hidden = page !== 'overview'
  $('#search').hidden = page !== 'search'
  $('.searchlink').hidden = page === 'search'
  $('#signals').hidden = page !== 'signals'
  $('#priority').hidden = $('#preview').hidden = page !== 'signals'
  $('#source').hidden = $('#articles').hidden = page === 'signals'
  $('#sectionTitle').textContent = page === 'overview' ? 'Top articles by topic score' : page === 'search' ? 'Top 20 matches' : 'All articles'
  $('#articles th:last-child').textContent = page === 'search' ? 'Query score' : 'Topic score'
  $('#topic').value = $('#source').value = $('#priority').value = ''
  sample = false
  render()
  if (page === 'overview') plot()
  if (page === 'search') $('input').focus()
  window.scrollTo(0,0)
}

window.addEventListener('hashchange', navigate)
document.querySelectorAll('select').forEach(select => select.onchange = render)
$('#preview').onclick = () => {
  sample = !sample
  $('#topic').value = $('#priority').value = ''
  render()
}
document.querySelectorAll('.bars button').forEach(button => button.onclick = () => {
  $('#topic').value = button.dataset.topic
  render()
  $('#feed').scrollIntoView()
})
function openDetail(button) {
  $('dialog article').replaceChildren(button.nextElementSibling.content.cloneNode(true))
  $('dialog h3').id = 'detail-title'
  $('dialog').showModal()
}
$('#feed').onclick = event => {
  const button = event.target.closest('.headline')
  if (button) openDetail(button)
}
const leadButton = $('.open-lead')
if (leadButton) leadButton.onclick = () => openDetail($('#signal-' + leadButton.dataset.signal))
$('#close').onclick = () => $('dialog').close()
document.addEventListener('keydown', event => {
  if (event.key === '/' && !event.target.matches('input,select') && !$('dialog').open) {
    event.preventDefault()
    location.hash = 'search'
    $('input').focus()
  }
})

$('#search').onsubmit = async event => {
  event.preventDefault()
  const query = $('input').value.trim()
  if (!query) return
  $('#search button').disabled = true
  $('#status').textContent = 'Searching with MiniLM…'
  try {
    const response = await fetch('/search?q=' + encodeURIComponent(query))
    if (!response.ok) throw Error()
    const results = await response.json()
    matches = []
    for (const result of results) {
      const row = articles.find(r => Number(r.dataset.id) === result.id)
      if (!row) continue
      row.dataset.match = result.score.toFixed(3)
      matches.push(row)
    }
    if (page === 'search') render()
  } catch {
    matches = null
    if (page === 'search') {
      render()
      $('#status').textContent = 'Search unavailable. Check that MiniLM is installed and cached.'
    }
  } finally {
    $('#search button').disabled = false
  }
}
navigate()

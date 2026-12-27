const menu = document.querySelector('.menu')
const navigation = document.querySelector('nav')
function setMenu(open) {
  menu.setAttribute('aria-expanded', String(open))
  navigation.classList.toggle('open', open)
}
document.documentElement.classList.add('js')
menu.addEventListener('click', () => setMenu(!navigation.classList.contains('open')))
document.addEventListener('click', e => {
  if (!menu.contains(e.target)) setMenu(false)
})
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && navigation.classList.contains('open')) {
    setMenu(false)
    menu.focus()
  }
})
document.addEventListener('focusin', e => {
  if (!e.target.closest('.topbar')) setMenu(false)
})

const pager = document.querySelector('.pager')
const pages = [...document.querySelectorAll('.reader article')]
const [prev, next] = pager.querySelectorAll('button')
let current = 0
function showPage(index) {
  if (index < 0 || index >= pages.length) return
  current = index
  pages.forEach((page, i) => page.hidden = i !== current)
  pager.querySelector('output').textContent = (current + 1) + ' / ' + pages.length
  const active = document.activeElement
  prev.disabled = current === 0
  next.disabled = current === pages.length - 1
  if (active === prev && prev.disabled) next.focus({preventScroll:true})
  if (active === next && next.disabled) prev.focus({preventScroll:true})
}
prev.addEventListener('click', () => showPage(current - 1))
next.addEventListener('click', () => showPage(current + 1))
pager.addEventListener('keydown', e => {
  if (e.key === 'ArrowLeft') showPage(current - 1)
  if (e.key === 'ArrowRight') showPage(current + 1)
})
showPage(0)
pager.hidden = false

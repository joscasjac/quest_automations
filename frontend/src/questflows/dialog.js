/* QuestFlows modal, for every app. SOURCE OF TRUTH: questflows-ui/questflows/dialog.js, copied into each app.
   We never use the browser's own alert, confirm and prompt. This is what to call instead:

     import './questflows/dialog.js'            // or <script src=".../dialog.js"> in a plain page
     await qfDialog.confirm(__('Delete this form? Its answers go too.'), { action: __('Delete'), danger: true })   -> true | false
     await qfDialog.alert({ title, message, action: __('Open the AI Team'), href: '/ai-team' })
     await qfDialog.prompt({ title, label, value, action })                           -> text | null
     await qfDialog.choose({ title, options: [{ label, hint, value }] })              -> value | null

   Texts arrive translated. A plain text is split: the question (or first sentence) is the title, the rest
   the explanation; or give { title, message } yourself. The action names what happens ("Delete", not "OK").
   Built on <dialog>, so focus, Escape and screen readers work by themselves,
   and it shows above any other window that is open. */
(() => {
  if (window.qfDialog) return

  const WORDS = {
    en: { ok: 'OK', cancel: 'Cancel', close: 'Close' },
    es: { ok: 'Aceptar', cancel: 'Cancelar', close: 'Cerrar' },
    de: { ok: 'OK', cancel: 'Abbrechen', close: 'Schließen' },
  }
  const words = () => {
    const lang = window.frappe?.boot?.lang || window.qf_flow_boot?.lang || document.documentElement.lang || 'en'
    return WORDS[String(lang).slice(0, 2)] || WORDS.en
  }

  const CSS = `
.qf-dialog{box-sizing:border-box;width:min(440px,calc(100vw - 32px));max-height:calc(100dvh - 32px);margin:auto;padding:24px;overflow:auto;pointer-events:auto;border:1px solid var(--border,#e9e6df);border-radius:16px;
background:var(--panel,#fff);color:var(--ink,#141513);font-family:var(--font,Geist,system-ui,sans-serif);font-size:14px;line-height:1.5;text-align:left;box-shadow:0 2px 6px rgba(20,21,19,.06),0 24px 64px rgba(20,21,19,.18)}
.qf-dialog::backdrop{background:rgba(20,21,19,.4)}
.qf-dialog h2{margin:0;font:600 18px/1.35 var(--font,Geist,system-ui,sans-serif);letter-spacing:-.02em;color:inherit;text-wrap:balance}
.qf-dialog p{margin:8px 0 0;color:var(--ink-2,#3d3f3a);white-space:pre-line;overflow-wrap:anywhere}
.qf-dialog label{display:block;margin:16px 0 0;font-size:13px;font-weight:500;color:var(--ink-2,#3d3f3a)}
.qf-dialog input{box-sizing:border-box;display:block;width:100%;height:40px;margin:6px 0 0;padding:0 12px;border:1px solid var(--border-2,#d5d1c7);border-radius:10px;background:var(--panel,#fff);color:inherit;font:inherit;font-size:15px}
.qf-dialog-foot{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:8px;margin-top:24px}
.qf-dialog-btn{box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;min-height:38px;padding:0 16px;border:1px solid var(--border-2,#d5d1c7);border-radius:var(--qf-pill,100px);background:var(--panel,#fff);color:var(--ink,#141513);font:500 14px/1.2 var(--font,Geist,system-ui,sans-serif);text-decoration:none;cursor:pointer}
.qf-dialog-btn:hover{background:var(--panel-3,#f4f2ed)}
.qf-dialog-btn.main{border-color:transparent;background:var(--qf-primary,#141513);color:var(--qf-on-primary,#fbfaf7)}
.qf-dialog-btn.main:hover{opacity:.88}
.qf-dialog-btn.danger{border-color:transparent;background:var(--danger-solid,#c0301f);color:#fff}
.qf-dialog-btn.danger:hover{opacity:.9}
.qf-dialog :is(.qf-dialog-btn,.qf-dialog-option,input):focus-visible{outline:2px solid var(--blue,#b93c00);outline-offset:2px}
.qf-dialog-options{display:flex;flex-direction:column;gap:6px;margin:16px -6px 0;padding:2px 6px;max-height:min(420px,50vh);overflow:auto}
.qf-dialog-option{box-sizing:border-box;flex:none;width:100%;min-height:44px;padding:9px 14px;border:1px solid var(--border,#e9e6df);border-radius:10px;background:var(--panel,#fff);color:inherit;font:500 14px/1.35 var(--font,Geist,system-ui,sans-serif);text-align:left;cursor:pointer}
.qf-dialog-option:hover{border-color:var(--border-2,#d5d1c7);background:var(--panel-2,#fcfbf9)}
.qf-dialog-option small{display:block;margin-top:2px;font-size:13px;font-weight:400;color:var(--muted,#5b5d57)}
@media (prefers-reduced-motion:no-preference){.qf-dialog[open]{animation:qf-dialog-in .16s cubic-bezier(.2,.8,.3,1)}.qf-dialog[open]::backdrop{animation:qf-dialog-fade .16s ease-out}}
@keyframes qf-dialog-in{from{opacity:0;transform:translateY(8px)}}
@keyframes qf-dialog-fade{from{opacity:0}}
@media (max-width:480px){.qf-dialog{padding:20px}.qf-dialog-foot .qf-dialog-btn{flex:1 1 auto;min-height:44px}}`

  const el = (tag, className, text) => {
    const node = document.createElement(tag)
    if (className) node.className = className
    if (text != null) node.textContent = text
    return node
  }

  // server messages can carry tags; here they are read as plain text
  const plain = (text) => String(text ?? '').replace(/<br\s*\/?>/gi, '\n').replace(/<\/?[a-z][^>]*>/gi, '').trim()
  function read(options, more) {
    const o = { ...(typeof options === 'string' ? { message: options } : options), ...more }
    o.title = plain(o.title)
    o.message = plain(o.message)
    if (!o.title) {
      const [, question, rest] = /^(.*?[?？]|.{1,140}?[.!])\s+(\S[\s\S]*)$/.exec(o.message) || []
      o.title = question || o.message
      o.message = rest || ''
    }
    return o
  }

  let count = 0
  function open(o, { answer, cancelled, build }) {
    if (!document.getElementById('qf-dialog-css')) {
      const style = el('style')
      style.id = 'qf-dialog-css'
      style.textContent = CSS
      document.head.append(style)
    }
    return new Promise((resolve) => {
      const id = `qf-dialog-${++count}`
      const box = el('dialog', 'qf-dialog')
      let result = cancelled
      const finish = (value) => {
        result = value
        box.close()
      }
      const heading = el('h2', '', o.title)
      heading.id = id
      box.setAttribute('aria-labelledby', id)
      box.append(heading)
      if (o.message) {
        const text = el('p', '', o.message)
        text.id = `${id}-text`
        box.setAttribute('aria-describedby', text.id)
        box.append(text)
      }
      const form = el('form')
      form.method = 'dialog'
      const field = build?.(form, finish, o)
      const foot = el('div', 'qf-dialog-foot')
      const button = (label, kind, value) => {
        const b = el('button', `qf-dialog-btn ${kind}`, label)
        b.type = 'button'
        b.addEventListener('click', () => finish(value()))
        foot.append(b)
        return b
      }
      let main
      if (o.cancel !== false) button(o.cancel || (answer ? words().cancel : words().close), '', () => cancelled)
      if (o.href) {
        main = el('a', 'qf-dialog-btn main', o.action)
        main.href = o.href
        if (o.newTab) {
          main.target = '_blank'
          main.rel = 'noopener'
        }
        main.addEventListener('click', () => finish(true))
        foot.append(main)
      } else if (answer) {
        main = button(o.action || words().ok, o.danger ? 'danger' : 'main', () => answer(field))
      }
      form.addEventListener('submit', (e) => {
        e.preventDefault()
        if (answer) finish(answer(field))
      })
      form.append(foot)
      box.append(form)
      // the page behind doesn't hear these clicks and keys: an open window there would close itself
      for (const type of ['pointerdown', 'mousedown', 'click', 'keydown', 'focusin']) box.addEventListener(type, (e) => e.stopPropagation())
      box.addEventListener('mousedown', (e) => {
        if (e.target !== box) return
        const at = box.getBoundingClientRect()
        const inside = e.clientX >= at.left && e.clientX <= at.right && e.clientY >= at.top && e.clientY <= at.bottom
        if (!inside) box.close()
      })
      box.addEventListener('close', () => {
        box.remove()
        resolve(result)
      })
      document.body.append(box)
      box.showModal()
      // on something that can't be undone, Enter by reflex should not do it
      ;(field || (o.danger ? foot.firstChild : main) || foot.firstChild)?.focus()
      field?.select?.()
    })
  }

  window.qfDialog = {
    alert: (options, more) => {
      const o = read(options, more)
      if (o.href) return open(o, { cancelled: false })
      return open({ ...o, cancel: false }, { answer: () => true, cancelled: true })
    },
    confirm: (options, more) => open(read(options, more), { answer: () => true, cancelled: false }),
    prompt: (options, more) =>
      open(read(options, more), {
        answer: (field) => field.value,
        cancelled: null,
        build(form, finish, o) {
          const label = el('label', '', o.label || '')
          const field = el('input')
          field.value = o.value || ''
          field.readOnly = !!o.readonly
          if (o.placeholder) field.placeholder = o.placeholder
          if (!o.label) field.setAttribute('aria-label', o.title || o.message || '')
          label.append(field)
          form.append(label)
          return field
        },
      }),
    choose: (options, more) =>
      open(read(options, more), {
        cancelled: null,
        build(form, finish, o) {
          const list = el('div', 'qf-dialog-options')
          for (const option of o.options || []) {
            const b = el('button', 'qf-dialog-option', option.label)
            b.type = 'button'
            if (option.hint) b.append(el('small', '', option.hint))
            b.addEventListener('click', () => finish(option.value))
            list.append(b)
          }
          form.append(list)
          return list.firstChild
        },
      }),
  }
})()

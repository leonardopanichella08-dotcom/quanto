import React, { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { Wordmark } from './ui'
import Engine from './Engine'
import './Vision.css'

/* «La visione»: stesso linguaggio della homepage (bianco, nero, giallo #F1E21B, tutto al centro, poche parole) e stessi messaggi del pitch v12.
   Ogni blocco compare quando entra in vista; con «riduci movimento» è già fermo. */
export function Reveal({ children, className = '', as: Tag = 'div' }) {
  const ref = useRef(null)
  const [inView, setInView] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return undefined
    if (typeof IntersectionObserver === 'undefined' || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) { setInView(true); return undefined }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setInView(true); io.disconnect() } }, { threshold: 0.18 })
    io.observe(el)
    return () => io.disconnect()
  }, [])
  return <Tag ref={ref} className={`v-rv ${inView ? 'in' : ''} ${className}`}>{children}</Tag>
}

const SECTIONS = [['apertura', 'Il problema'], ['calcolo', 'L’idea'], ['motore', 'Un motore, due mercati'], ['visione', 'La visione'], ['promesse', 'Cosa non promettiamo'], ['chiusura', 'Inizia']]
const PHASES = ['Finanza agevolata', 'Motore agentico e previsionale', 'Motore privato di ogni studio', 'Infrastruttura per studi, gestionali e fornitori']

export default function Vision({ onGoHome, onStart, onSupply }) {
  const [active, setActive] = useState(0)
  const [glass, setGlass] = useState(false)
  useEffect(() => {
    const els = SECTIONS.map(([id]) => document.getElementById(id)).filter(Boolean)
    const io = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) setActive(SECTIONS.findIndex(([id]) => id === e.target.id)) }), { threshold: 0.45 })
    els.forEach((el) => io.observe(el))
    const on = () => setGlass(window.scrollY > 24)
    on()
    window.addEventListener('scroll', on, { passive: true })
    return () => { io.disconnect(); window.removeEventListener('scroll', on) }
  }, [])
  const go = (id) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })

  return (
    <div className="qt-vision">
      <nav className={`v-nav${glass ? ' is-glass' : ''}`}><div className="v-pill">
        <button className="v-back" onClick={onGoHome}><ArrowLeft size={14} /><Wordmark height={14} className="v-wordmark" /></button>
        <button className="v-cta" onClick={onStart}>Richiedi accesso</button>
      </div></nav>

      <ol className="v-index" aria-label="Sezioni">
        {SECTIONS.map(([id, label], i) => <li key={id}><button className={i === active ? 'on' : ''} onClick={() => go(id)} aria-label={label}><span>{label}</span></button></li>)}
      </ol>

      <section className="v-sect first" id="apertura"><div className="v-wrap">
        <Reveal as="h1">L’incentivo c’è.<br />Il problema è <mark>usarlo</mark>.</Reveal>
        <Reveal as="p" className="v-lede">Regole diverse per ogni misura, budget fatti a mano, errori che costano il contributo.</Reveal>
      </div></section>

      <section className="v-sect" id="calcolo"><div className="v-wrap">
        <Reveal as="h2">Non si indovina.<br />Si calcola.</Reveal>
        <div className="v-principles">
          {[['Deterministico', 'Stessi dati, stesso risultato.'], ['Fonti dichiarate', 'Ogni regola cita il suo testo ufficiale.'], ['Verificabile', 'Ogni numero si può ricostruire.']].map(([t, b]) => (
            <Reveal key={t} className="v-principle"><h3>{t}</h3><p>{b}</p></Reveal>
          ))}
        </div>
      </div></section>

      <section className="v-sect" id="motore"><div className="v-wrap">
        <Reveal as="h2">Un motore, due mercati.</Reveal>
        <Reveal><Engine onProfessional={onGoHome} onSupply={onSupply} /></Reveal>
      </div></section>

      <section className="v-sect" id="visione"><div className="v-wrap">
        <Reveal as="h2">Ogni studio avrà il suo motore di AI <mark>privato</mark>.</Reveal>
        <Reveal as="p" className="v-lede">E lo stesso motore collegherà imprese, professionisti, fornitori e incentivi pubblici.</Reveal>
        <Reveal><img className="v-moon" src="/landing/assistente-sfondo.webp" width="1693" height="929" alt="I quattro agenti di QUANTO sulla luna" loading="lazy" /></Reveal>
        <ol className="v-phases">{PHASES.map((t, k) => <Reveal as="li" key={t} className={k === 0 ? 'now' : ''}><span>{k + 1}</span>{t}</Reveal>)}</ol>
        <Reveal as="p" className="v-small">Ogni fase parte quando i risultati della precedente la giustificano.</Reveal>
      </div></section>

      <section className="v-sect" id="promesse"><div className="v-wrap">
        <Reveal as="h2">Cosa non promettiamo.</Reveal>
        <Reveal as="p" className="v-lede">Nessun finanziamento garantito. Nessun acquisto gratuito. I dati di uno studio non diventano contatti per i fornitori.</Reveal>
      </div></section>

      <section className="v-sect last" id="chiusura"><div className="v-wrap">
        <Reveal as="h2">Prova QUANTO con un cliente vero.</Reveal>
        <Reveal className="v-ctas">
          <button className="v-cta big" onClick={onStart}>Richiedi accesso<ArrowRight size={15} /></button>
          <button className="v-link" onClick={onGoHome}>Torna al prodotto</button>
        </Reveal>
      </div></section>

      <footer className="v-foot"><div className="v-wrap">© 2026 QUANTO · una macchina che non indovina mai.</div></footer>
    </div>
  )
}

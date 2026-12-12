import React, { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, MessageCircle, X } from 'lucide-react'

/**
 * Il tutorial che si apre al primo ingresso: nove schermate, ognuna con lo schermo vero dell'app dentro una cornice.
 * Le immagini sono le schermate reali (public/landing/app-*.webp); dove non c'è una schermata (candidatura, assistente) il riquadro
 * è disegnato con gli stessi elementi dell'interfaccia. L'assistente ha un leggero bagliore: basta chiedere, e l'utente resta libero.
 */
const SLIDES = [
  { kind: 'welcome', title: 'Benvenuto in QUANTO', text: 'Trovi le agevolazioni giuste per ogni cliente, prepari il budget del bando e lo controlli con 60 criteri. Oggi è tutto gratuito, con token illimitati.' },
  { kind: 'shot', img: '/landing/app-cliente.webp', step: '1', title: 'Crea il cliente', text: '«+ Nuovo cliente» nel menu. Una domanda per schermata: forma, soci, regione, settore. Se c’è, carica il bilancio.' },
  { kind: 'shot', img: '/landing/app-agevolazioni.webp', step: '2', title: 'Vedi cosa può chiedere', text: 'In «Finanziamenti» trovi bandi e agevolazioni divisi. Verde = adatto. «Da verificare» dice cosa manca. Le escluse hanno il motivo scritto.' },
  { kind: 'shot', img: '/landing/app-piano.webp', step: '3', title: 'Il piano: chi paga cosa', text: 'L’Allocazione decide quale agevolazione paga ogni spesa, senza sovrapposizioni e nei limiti del de minimis.' },
  { kind: 'shot', img: '/landing/app-budget.webp', step: '4', title: 'Il budget del bando', text: 'Scegli il bando e premi «Prepara il budget». Le voci si compilano dai documenti; ogni voce passa i 60 controlli, con il motivo se non va.' },
  { kind: 'shot', img: '/landing/app-confronto.webp', step: '5', title: 'Confronta con budget simili', text: 'Il Confronto mostra come hanno diviso il budget imprese simili. Salvarlo nello studio è lo standard; pubblicarlo per tutti, in forma anonima, ti mette da parte 0,5 token.' },
  { kind: 'apply', step: '6', title: 'La candidatura', text: 'Orbita prepara la bozza dei testi dal budget e dalle risposte del cliente. Tu correggi e scarichi.' },
  { kind: 'assistant', title: 'Oppure chiedi all’assistente', text: 'Non devi ricordare dove si trova ogni cosa. Scrivi cosa vuoi fare e l’assistente apre la pagina giusta o lo fa per te. Quando vuoi, torni a fare da solo.' },
  { kind: 'start', title: 'Tutto pronto', text: 'Inizia dal primo cliente. Il tutorial resta nella Guida, se vuoi rivederlo.' },
]

function Frame({ children }) {
  return (
    <div className="tut-frame" aria-hidden="true">
      <div className="tut-frame-bar"><i /><i /><i /><span>quanto</span></div>
      <div className="tut-frame-body">{children}</div>
    </div>
  )
}

function Visual({ s }) {
  if (s.kind === 'shot') return <Frame><img src={s.img} alt="" loading="eager" /></Frame>
  if (s.kind === 'welcome') {
    return (
      <div className="tut-welcome">
        <img src="/landing/mascotte-squadra.webp" alt="" />
        <div className="tut-free"><span className="tut-inf">∞</span><span><b>Token illimitati</b><small>Gratuito al 100%, per ora</small></span></div>
      </div>
    )
  }
  if (s.kind === 'apply') {
    return (
      <Frame>
        <div className="tut-mock">
          <div className="tut-mock-h"><img src="/landing/mascotte-orbita.webp" alt="" /><span><b>Candidatura</b><small>Bozza pronta da correggere</small></span></div>
          {['Descrizione dell’impresa', 'Il progetto e gli obiettivi', 'Piano delle spese', 'Tempi e risultati'].map((t, i) => (
            <div key={t} className="tut-mock-row"><span className="dot" style={{ animationDelay: `${i * 0.25}s` }} />{t}<em>{i < 3 ? 'scritto' : 'da completare'}</em></div>
          ))}
        </div>
      </Frame>
    )
  }
  if (s.kind === 'assistant') {
    return (
      <div className="tut-asst">
        <div className="tut-asst-bg" />
        <div className="tut-asst-chat">
          <p className="me">Trova i bandi per il Bar di Giulia</p>
          <p className="it">Apro Finanziamenti e controllo le misure per un bar nel Lazio…</p>
        </div>
        <span className="tut-asst-btn asst-glow"><MessageCircle className="w-4 h-4" />Assistente<small>fa lui per te</small></span>
      </div>
    )
  }
  return (
    <div className="tut-welcome">
      <span className="tut-asst-btn asst-glow"><MessageCircle className="w-4 h-4" />Assistente<small>fa lui per te</small></span>
      <p className="tut-hint">Lo trovi sempre nel menu e, sul telefono, in alto.</p>
    </div>
  )
}

export default function Tutorial({ onClose, onNewClient }) {
  const [i, setI] = useState(0)
  const touch = useRef(null)
  const last = i === SLIDES.length - 1
  const go = useCallback((d) => setI((x) => Math.max(0, Math.min(SLIDES.length - 1, x + d))), [])
  useEffect(() => {
    const key = (e) => { if (e.key === 'ArrowRight') go(1); else if (e.key === 'ArrowLeft') go(-1); else if (e.key === 'Escape') onClose() }
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', key)
    return () => { document.body.style.overflow = prev; window.removeEventListener('keydown', key) }
  }, [go, onClose])
  useEffect(() => { SLIDES.forEach((x) => { if (x.img) { const im = new Image(); im.src = x.img } }) }, [])
  const s = SLIDES[i]
  return (
    <div className="tut-backdrop" role="dialog" aria-modal="true" aria-label="Come si usa QUANTO">
      <div className="tut-card"
        onTouchStart={(e) => { touch.current = e.touches[0].clientX }}
        onTouchEnd={(e) => { if (touch.current == null) return; const dx = e.changedTouches[0].clientX - touch.current; if (Math.abs(dx) > 50) go(dx < 0 ? 1 : -1); touch.current = null }}>
        <button className="tut-close" onClick={onClose} aria-label="Chiudi il tutorial"><X className="w-4 h-4" /></button>
        <div className="tut-visual" key={`v${i}`}><Visual s={s} /></div>
        <div className="tut-text" key={`t${i}`}>
          {s.step && <span className="tut-step">Passo {s.step}</span>}
          <h2>{s.title}</h2>
          <p>{s.text}</p>
        </div>
        <div className="tut-foot">
          <div className="tut-dots" role="tablist" aria-label="Schermate">
            {SLIDES.map((x, k) => <button key={k} role="tab" aria-selected={k === i} aria-label={`Schermata ${k + 1} di ${SLIDES.length}`} className={k === i ? 'on' : ''} onClick={() => setI(k)} />)}
          </div>
          <div className="tut-nav">
            {i > 0 ? <button className="btn" onClick={() => go(-1)} aria-label="Indietro"><ArrowLeft className="w-3.5 h-3.5" /></button> : <button className="btn" onClick={onClose}>Salta</button>}
            {last
              ? <button className="btn-primary" onClick={() => { onClose(); onNewClient?.() }}>Crea il primo cliente<ArrowRight className="w-3.5 h-3.5" /></button>
              : <button className="btn-primary" onClick={() => go(1)}>Avanti<ArrowRight className="w-3.5 h-3.5" /></button>}
          </div>
        </div>
      </div>
    </div>
  )
}

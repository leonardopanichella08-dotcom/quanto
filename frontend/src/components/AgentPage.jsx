import React, { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { Wordmark } from './ui'
import './AgentPage.css'

/* La pagina di un agente: come lavora davvero, passo per passo. I contenuti vengono dal documento degli agenti (docs/agenti/I_tre_agenti.md)
   e dal codice (measures.py, allocation_engine.py, deterministic_engine.py, templates): gli esempi sono «numeri di scuola» dichiarati come tali.
   In apertura una scena con l'ambiente (mai l'agente ritagliato), sempre intera. Niente video (7/12). */
export const AGENT_PAGES = {
  fiuto: {
    name: 'Fiuto', role: 'Agevolazioni', n: 1, img: '/landing/mascotte-fiuto.webp', scene: { src: '/landing/scena-fiuto.webp', w: 928, h: 1152, alt: 'Fiuto saluta alla reception' },
    line: 'Trova le agevolazioni che spettano all’impresa: esoneri sulle assunzioni, crediti d’imposta, incentivi.',
    steps: [
      ['Legge l’impresa', 'Tipo di impresa, regione, dipendenti, DURC: dai documenti già caricati. Se un dato manca lo chiede, non lo indovina.'],
      ['Controlla le misure', '13 misure in 6 famiglie, ognuna con la fonte e il grado di verifica. Ogni misura esce applicabile, da verificare, non applicabile o scaduta.'],
      ['Calcola quanto vale', 'Tetto mensile per mesi, per una assunzione, al massimo. È un massimo, non un incasso: non supera i contributi davvero dovuti.'],
      ['Non somma ciò che si esclude', 'Gli esoneri dello stesso gruppo sono alternativi: per ogni assunzione conta solo il più ricco.'],
      ['Collega la crescita', 'Dai ricavi previsti ricava quante persone servono e a ognuna assegna la misura migliore.'],
    ],
    example: { title: 'Un esempio, con numeri di scuola', rows: [['Impresa', 'srl in Puglia, 8 dipendenti, DURC regolare'], ['Crescita prevista', '+20% di ricavi → 2 assunzioni'], ['Misura', 'Bonus Giovani in zona ZES'], ['Valore', '650 € × 24 mesi = 15.600 € per persona']], end: 'Fino a 31.200 € per le due assunzioni, al massimo.' },
    rules: ['Le misure «da verificare» non entrano mai nei totali.', 'Nessun importo senza una fonte scritta.', 'Le misure regionali si cercano nel catalogo, filtrate per la regione dell’impresa.'],
  },
  riparto: {
    name: 'Riparto', role: 'Allocazione', n: 2, img: '/landing/mascotte-riparto.webp', scene: { src: '/landing/scena-ufficio.webp', w: 1376, h: 768, alt: 'Riparto in ufficio con gli altri agenti' },
    line: 'Decide quale agevolazione paga quale spesa, senza mai contare due volte la stessa voce.',
    steps: [
      ['Compone le spese dell’anno', 'Dal budget dell’azienda, dal piano degli investimenti o dalla previsione sul bilancio. Ogni riga dice da dove viene.'],
      ['Giudica ogni bando', 'Apertura, spese ammesse, settore, territorio, dimensione. Un solo «no» e il bando è non adatto, con il motivo scritto.'],
      ['Studia i bandi affini', 'Quelli del catalogo con più affinità si studiano a fondo, uno dopo l’altro: solo i bandi studiati entrano nel piano.'],
      ['Ottimizza la combinazione', 'Un modello matematico esatto rispetta tetti, intensità, non cumulabilità, massimali e de minimis. Stessi dati, stesso piano.'],
      ['Scrive un budget per bando', 'Il personale si divide tra i bandi senza superare il 100% del tempo. Sei controlli incrociati prima di consegnare.'],
    ],
    example: { title: 'Un esempio verificato con il motore vero', rows: [['Spese', 'macchinario 100.000 € · consulenza 30.000 €'], ['Fondo A', '40% su beni e consulenze, tetto 30.000 €'], ['Fondo B', '50% sui soli beni, de minimis residuo 20.000 €'], ['Piano', 'B sul macchinario 20.000 € · A sulla consulenza 12.000 €']], end: '32.000 €: più dei 30.000 € della soluzione «ovvia».' },
    rules: ['Solo i bandi adatti entrano nella somma.', 'Una spesa non si copre oltre il 100%.', 'Il valore atteso si calcola solo con probabilità e costi indicati da una persona.'],
  },
  spunta: {
    name: 'Spunta', role: 'Budget', n: 3, img: '/landing/mascotte-spunta.webp', scene: { src: '/landing/scena-spunta.webp', w: 928, h: 1152, alt: 'Spunta saluta in ufficio' },
    line: 'Scrive la bozza del budget dai documenti e la controlla con 60 criteri, prima che lo faccia l’ente.',
    steps: [
      ['Parte dall’azienda', 'Personale persona per persona (RAL, livello, contratto, quota di tempo) e le altre spese con importo, fonte e documento.'],
      ['Toglie ciò che il bando esclude', 'Le voci non ammesse dal bando non entrano nella bozza: non si gonfia un budget.'],
      ['Controlla ogni voce', '60 criteri deterministici: ammessa, ridotta, respinta o in attesa di un documento, con la regola che lo dice.'],
      ['Verifica tutto insieme', 'Tetti per categoria, cumulo con gli altri aiuti, persone mai oltre il 100% del tempo.'],
      ['Firma il risultato', 'Ogni budget controllato lascia un’impronta firmata nel registro: chiunque può verificare che nulla sia cambiato.'],
    ],
    example: { title: 'Cosa ti dice, in cima alla pagina', rows: [['Ho fatto', 'ho preparato 5 budget dal piano'], ['Ho trovato', '12 voci ammesse su 14, 2 ridotte'], ['Verificati insieme', 'nessun conflitto'], ['Mi serve da te', '1 voce aspetta il CUP']], end: 'Un solo pulsante, che cambia con il passo successivo.' },
    rules: ['I costi ordinari non diventano costi di progetto.', 'Un’ora di lavoro non si rendiconta a due bandi.', 'Ogni esito cita la regola del bando da cui viene.'],
  },
  duo: {
    name: 'Duo', role: 'Confronto', n: 4, img: '/landing/mascotte-duo.webp', scene: { src: '/landing/scena-bosco.webp', w: 1376, h: 768, alt: 'Duo nel bosco di notte con gli altri agenti' },
    line: 'Confronta il tuo budget con quelli di chi ha già partecipato: una statistica spiegabile, non un’opinione.',
    steps: [
      ['Cerca chi somiglia', 'Sei livelli, dal più preciso (stessa nicchia e stesso bando) al più generale. Si usa il primo con almeno 3 budget.'],
      ['Pesa gli esiti', 'Ammesso pesa 3, presentato 1,5, bozza 1, non ammesso 0,25: i budget che hanno vinto guidano il consiglio.'],
      ['Calcola il consiglio', 'Per ogni voce la media pesata e l’intervallo «di solito tra».'],
      ['Misura la distanza', 'Quanto il tuo budget si scosta dal consiglio, e su quale voce. Entro il 10% è «vicino».'],
      ['Protegge i clienti', 'Dei budget altrui si usa un gruppo solo se ha almeno 3 budget: nessuno può risalire a un cliente.'],
    ],
    example: { title: 'Un esempio, con numeri di scuola', rows: [['Ammesso (peso 3)', 'personale 60 · beni 30 · consulenze 10'], ['Bozza (peso 1)', '50 · 30 · 20'], ['Non ammesso (peso 0,25)', '20 · 70 · 10'], ['Consiglio', '55,3% · 32,4% · 12,4%']], end: 'Un budget 50 · 35 · 15 dista il 5,3%: vicino.' },
    rules: ['La fiducia è alta solo con almeno 8 budget reali dello stesso bando e nicchia.', 'Con meno di 3 budget reali la fiducia è sempre bassa, e lo dice.', 'Gli esempi di avvio pesano la metà e spariscono quando arrivano i dati veri.'],
  },
  orbita: {
    name: 'Orbita', role: 'Candidatura', n: 5, img: '/landing/mascotte-orbita.webp', scene: { src: '/landing/luna-agenti.webp', w: 1672, h: 941, alt: 'Orbita sulla luna con gli altri quattro agenti' },
    line: 'Scrive la candidatura: cosa premia il bando, le domande del modulo e una prima bozza dei testi, solo con dati veri.',
    steps: [
      ['Legge i moduli del bando', 'Cerca nella pagina ufficiale il modulo di domanda, il formulario, gli allegati e le dichiarazioni. Ogni voce riporta il testo esatto e il documento da cui viene.'],
      ['Trova cosa premia il bando', 'Per ogni domanda dice quale criterio di valutazione conta e quanti punti vale, quando il bando lo scrive.'],
      ['Ascolta il progetto', 'Otto domande semplici: cosa fa, che problema risolve, chi sono i clienti, cosa lo rende diverso, chi ci lavora, le tappe, i risultati, le prove già raccolte.'],
      ['Scrive la bozza', 'Usa solo il racconto del cliente e le cifre del budget. Dove manca un dato scrive «[dato da inserire]»: non lo inventa.'],
      ['Controlla i numeri', 'Se il testo viene riscritto con un altro strumento, segnala ogni numero che non risulta nei dati prima dell’invio.'],
    ],
    example: { title: 'Cosa trovi nella pagina', rows: [['Domande', 'lette nel formulario ufficiale'], ['Per ogni domanda', 'cosa premia il bando, con i punti'], ['Bozza', 'dal racconto del progetto e dal budget'], ['Dati mancanti', 'segnati come «[dato da inserire: …]»']], end: 'Si scarica in Word, pronta da rivedere con il cliente.' },
    rules: ['Nessun numero che non venga dal budget o dal cliente.', 'Nella richiesta da copiare in un’AI esterna non ci sono nome, partita IVA né recapiti.', 'La bozza è un punto di partenza: la firma resta allo studio.'],
  },
}
const ORDER = ['fiuto', 'riparto', 'spunta', 'duo', 'orbita']

function Reveal({ children, className = '', as: Tag = 'div' }) {
  const ref = useRef(null)
  const [inView, setInView] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') { setInView(true); return undefined }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setInView(true); io.disconnect() } }, { threshold: 0.15 })
    io.observe(el)
    return () => io.disconnect()
  }, [])
  return <Tag ref={ref} className={`ag-rv ${inView ? 'in' : ''} ${className}`}>{children}</Tag>
}

export default function AgentPage({ id, onHome, onAgent, onStart }) {
  const a = AGENT_PAGES[id] || AGENT_PAGES.fiuto
  const next = ORDER[(ORDER.indexOf(id) + 1) % ORDER.length]
  const nx = AGENT_PAGES[next]
  useEffect(() => { window.scrollTo({ top: 0 }) }, [id])
  return (
    <div className="qt-agent">
      <nav className="ag-nav"><div className="ag-pill">
        <button className="ag-back" onClick={onHome}><ArrowLeft size={14} /><Wordmark height={14} className="ag-wordmark" /></button>
        <div className="ag-others">{ORDER.map((k) => <button key={k} className={k === id ? 'on' : ''} onClick={() => onAgent(k)}><img src={AGENT_PAGES[k].img} alt="" />{AGENT_PAGES[k].name}</button>)}</div>
        <button className="ag-cta" onClick={onStart}>Richiedi accesso</button>
      </div></nav>

      <header className="ag-hero" key={id}>
        <p className="ag-kicker"><span>{a.n}</span>{a.role}</p>
        <h1>{a.name}</h1>
        <p className="ag-line">{a.line}</p>
        <img key={a.scene.src} src={a.scene.src} width={a.scene.w} height={a.scene.h} alt={a.scene.alt} className="ag-scene" />
      </header>

      <section className="ag-sect"><div className="ag-wrap">
        <Reveal as="h2">Come lavora</Reveal>
        <ol className="ag-steps">
          {a.steps.map(([t, b], k) => (
            <Reveal as="li" key={t}><span className="ag-num">{String(k + 1).padStart(2, '0')}</span><div><h3>{t}</h3><p>{b}</p></div></Reveal>
          ))}
        </ol>
      </div></section>

      <section className="ag-sect"><div className="ag-wrap ag-two">
        <Reveal className="ag-card">
          <p className="ag-card-head">{a.example.title}</p>
          {a.example.rows.map(([k, v]) => <div key={k} className="ag-row"><span>{k}</span><span>{v}</span></div>)}
          <p className="ag-card-end">{a.example.end}</p>
        </Reveal>
        <Reveal className="ag-rules">
          <p className="ag-card-head">Regole che non cambia mai</p>
          <ul>{a.rules.map((r) => <li key={r}>{r}</li>)}</ul>
        </Reveal>
      </div></section>

      <section className="ag-sect ag-last"><div className="ag-wrap ag-next">
        <button className="ag-nextcard" onClick={() => onAgent(next)}>
          <img src={nx.img} alt="" />
          <span><small>{next === ORDER[0] ? "La pratica è pronta. Con il prossimo cliente si riparte da" : "Poi il lavoro passa a"}</small><b>{nx.name} · {nx.role}</b></span>
          <ArrowRight size={18} />
        </button>
        <button className="ag-cta big" onClick={onStart}>Richiedi accesso<ArrowRight size={15} /></button>
      </div></section>

      <footer className="ag-foot"><div className="ag-wrap">© 2026 QUANTO · gli esempi usano numeri di scuola.</div></footer>
    </div>
  )
}

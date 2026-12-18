import React, { useEffect, useMemo, useState } from 'react'
import { FUNCTIONS, GLOSSARY, QUICKSTART } from '../data/help'
import { useNav } from '../lib/nav'
import TutorialVideo from './TutorialVideo'
import { TUTORIALS } from '../data/tutorials'
import { BookOpen } from 'lucide-react'
import { PageHead } from './ui'
import MerkleLab from './MerkleLab'
import QuantoDocs from './QuantoDocs'

const SECTIONS = [['video', 'Video'], ['percorso', 'Percorso rapido'], ['merkle', 'Merkle Root passo passo'], ['funzioni', 'Ogni funzione, con un esempio'], ['glossario', 'Glossario'], ['documenti', 'Documenti']]

function Quickstart() {
  const nav = useNav()
  const go = ['profilo', 'bandi', 'canvas', 'canvas', 'canvas', 'auditor']          // una pagina per ogni passo di QUICKSTART, nello stesso ordine
  return (
    <div className="space-y-4">
      <p className="text-sm text-ink-2 leading-relaxed max-w-2xl">QUANTO controlla il budget di una domanda di finanziamento: prende le regole del bando, verifica ogni spesa e ti dice cosa è finanziabile, cosa va ridotto e perché. Il percorso è sempre lo stesso, in sei passi.</p>
      <ol className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {QUICKSTART.map((s, i) => (
          <li key={s.t}>
            <button type="button" onClick={() => nav.go(go[i])} className="card p-6 h-full w-full text-left flex flex-col items-start justify-start gap-2 hover:-translate-y-0.5 transition duration-200">
              <span className="w-6 h-6 rounded-full bg-liquid text-ink text-xs font-bold flex items-center justify-center">{i + 1}</span>
              <p className="text-sm font-semibold">{s.t}</p>
              <p className="text-xs text-ink-2 leading-relaxed">{s.d}</p>
            </button>
          </li>
        ))}
      </ol>
      <div className="card p-6 space-y-3">
        <p className="text-sm font-semibold">Tre cose da tenere a mente</p>
        <ul className="list-disc pl-5 space-y-1.5 text-xs text-ink-2 leading-relaxed">
          <li><strong className="text-ink">I numeri non sono “stimati”.</strong> Il motore fa solo calcoli esatti e ripetibili: stessi dati, stesso risultato.</li>
          <li><strong className="text-ink">Se manca un dato, il controllo non parte</strong> e lo vedi come “non valutato”. Non viene mai contato come superato.</li>
          <li><strong className="text-ink">Nota professionale: verifica le regole sul testo ufficiale</strong> prima di presentare la domanda per il cliente. Ogni regola mostra la sua fonte e quanto è affidabile.</li>
        </ul>
      </div>
    </div>
  )
}

function Functions() {
  return (
    <div className="space-y-3">
      <p className="text-xs text-ink-2">Per ogni pagina, ogni funzione: cosa fa e un esempio. Gli importi degli esempi servono solo a spiegare come funziona.</p>
      {FUNCTIONS.map((g, gi) => (
        <details key={g.page} open={gi === 0} className="card group">
          <summary className="cursor-pointer list-none px-4 py-3 flex items-center justify-between">
            <span className="text-sm font-semibold">{g.page}</span>
            <span className="text-xs text-mute">{g.items.length} funzioni</span>
          </summary>
          <div className="px-4 pb-4 grid md:grid-cols-2 gap-x-8 gap-y-4 border-t border-line pt-4">
            {g.items.map((it) => (
              <div key={it.name} className="space-y-1">
                <p className="text-sm font-medium text-ink">{it.name}</p>
                <p className="text-xs text-ink-2 leading-relaxed">{it.what}</p>
                <p className="text-xs text-ink-2 leading-relaxed border-l-2 border-brand/40 pl-3"><span className="text-mute">Esempio · </span>{it.example}</p>
              </div>
            ))}
          </div>
        </details>
      ))}
    </div>
  )
}

function Glossary() {
  const [q, setQ] = useState('')
  const list = useMemo(() => {
    const n = q.trim().toLowerCase()
    return Object.entries(GLOSSARY).map(([id, g]) => ({ id, ...g }))
      .filter((g) => !n || `${g.term} ${g.text} ${g.example}`.toLowerCase().includes(n))
      .sort((a, b) => a.term.localeCompare(b.term, 'it'))
  }, [q])
  return (
    <div className="space-y-4">
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cerca una parola (es. TFR, cumulo, impronta…)" aria-label="Cerca nel glossario" className="field max-w-md" />
      <div className="grid md:grid-cols-2 gap-3">
        {list.map((g) => (
          <div key={g.id} className="card p-4 space-y-1">
            <p className="text-sm font-semibold">{g.term}</p>
            <p className="text-xs text-ink-2 leading-relaxed">{g.text}</p>
            <p className="text-xs text-ink-2 leading-relaxed"><span className="text-mute">Esempio · </span>{g.example}</p>
          </div>
        ))}
        {list.length === 0 && <p className="text-xs text-mute italic">Nessuna parola trovata.</p>}
      </div>
    </div>
  )
}

function Videos() {
  return (
    <div className="space-y-4">
      <p className="text-sm text-ink-2">Video brevi che mostrano gli strumenti in azione. Li ritrovi anche nella pagina di ogni strumento. I numeri sono esempi con un’azienda di prova fittizia.</p>
      {Object.keys(TUTORIALS).filter((id) => !TUTORIALS[id].hidden).map((id) => <div key={id} className="space-y-1"><p className="text-[11px] text-mute px-1">Nell’app: {TUTORIALS[id].page}</p><TutorialVideo variant="card" id={id} /></div>)}
    </div>
  )
}

export default function Guida({ anchor }) {
  const [section, setSection] = useState(SECTIONS.some(([id]) => id === anchor) ? anchor : 'percorso')
  useEffect(() => { if (SECTIONS.some(([id]) => id === anchor)) setSection(anchor) }, [anchor])
  return (
    <div className="space-y-6">
      <PageHead icon={BookOpen} title="Guida" sub={<>Tutto quello che serve per capire QUANTO, con parole semplici ed esempi. Nelle altre pagine trovi anche le icone <span className="inline-flex w-4 h-4 rounded-full border border-line-strong text-[11px] items-center justify-center align-middle">?</span> e le parole sottolineate a puntini: cliccale per una spiegazione al volo.</>} />
      <button type="button" className="btn-primary" onClick={() => window.dispatchEvent(new Event('quanto-tutorial'))}>Rivedi il tutorial in 9 schermate</button>
      <div className="flex flex-wrap gap-x-6 gap-y-2 border-b border-line">
        {SECTIONS.map(([id, label]) => (
          <button key={id} type="button" onClick={() => setSection(id)}
            className={`pb-2.5 text-sm -mb-px border-b-2 transition ${section === id ? 'border-brand text-ink' : 'border-transparent text-ink-2 hover:text-ink'}`}>{label}</button>
        ))}
      </div>
      {section === 'video' && <Videos />}
      {section === 'percorso' && <><TutorialVideo variant="card" id="T00" /><Quickstart /></>}
      {section === 'merkle' && <MerkleLab />}
      {section === 'funzioni' && <Functions />}
      {section === 'glossario' && <Glossary />}
      {section === 'documenti' && <QuantoDocs />}
    </div>
  )
}

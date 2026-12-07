import React, { useEffect } from 'react'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { Wordmark } from './ui'
import { Reveal } from './Vision'
import { Field } from './Engine'
import './Vision.css'
import './SupplyPage.css'

/* La pagina di QUANTO Supply (indirizzo diretto: /?tab=supply). Contenuti dal dossier v5.0, Modulo 18.2.
   Supply è da validare: si parla al futuro, niente clienti, prezzi o risultati; l'esempio è dichiarato come illustrativo. */
const STEPS = [
  ['Il tuo catalogo', 'Cosa vendi, a che prezzo, in quale zona.'],
  ['Gli incentivi', 'Le misure pubbliche che possono sostenere l’acquisto.'],
  ['Le imprese', 'Quelle compatibili, nella tua zona.'],
  ['La verifica', 'Requisiti, spese e condizioni. Il settore giusto non basta.'],
  ['La vendita', 'Una proposta con un motivo concreto. Poi si misura il margine in più.'],
]
const FOR = ['Macchinari', 'Attrezzature professionali', 'Impianti ed energia', 'Automazione e software', 'Ristorazione e hotel', 'Edilizia', 'Sicurezza']
const STAGES = ['Incentivo possibile', 'Prima verifica', 'Requisiti confermati', 'Domanda presentata', 'Domanda approvata', 'Beneficio ottenuto']

export default function SupplyPage({ onHome }) {
  useEffect(() => { window.scrollTo({ top: 0 }) }, [])
  return (
    <div className="qt-vision qt-supply">
      <nav className="v-nav is-glass"><div className="v-pill">
        <button className="v-back" onClick={onHome}><ArrowLeft size={14} /><Wordmark height={14} className="v-wordmark" /></button>
        <span className="s-state">In validazione</span>
      </div></nav>

      <header className="s-hero"><div className="v-wrap">
        <p className="s-name">QUANTO Supply</p>
        <h1>Trova chi può comprare,<br />grazie a un incentivo.</h1>
        <p className="v-lede">Per chi vende macchinari, impianti e tecnologie alle imprese.</p>
        <Field className="s-field" />
        <p className="s-legend"><span><i />imprese</span><span><i className="w" />compatibili</span><span><i className="y" />verificate</span></p>
      </div></header>

      <section className="v-sect"><div className="v-wrap">
        <Reveal as="h2">Una vendita che oggi si perde.</Reveal>
        <div className="s-two">
          <Reveal className="s-box"><small>Tu</small><b>Non sai quali clienti possono usare un incentivo.</b></Reveal>
          <Reveal className="s-box"><small>Il tuo cliente</small><b>Non sa che l’incentivo esiste. E rimanda l’acquisto.</b></Reveal>
        </div>
      </div></section>

      <section className="v-sect s-gray"><div className="v-wrap">
        <Reveal as="h2">Come funzionerà.</Reveal>
        <ol className="s-steps">{STEPS.map(([t, b], k) => <Reveal as="li" key={t}><span>{k + 1}</span><h3>{t}</h3><p>{b}</p></Reveal>)}</ol>
        <Reveal as="p" className="v-small">Lo stesso motore di QUANTO Professional, che calcola e controlla i budget.</Reveal>
      </div></section>

      <section className="v-sect"><div className="v-wrap">
        <Reveal as="h2">Un esempio.</Reveal>
        <Reveal className="s-ex">
          <p>Un macchinario da <b>20.000 €</b></p>
          <div className="s-bar"><i><b>12.000 €</b>li paga l’impresa</i><i className="y"><b>8.000 €</b>l’incentivo</i></div>
          <p>Per l’impresa cambia il costo. Per te cambia la risposta.</p>
        </Reveal>
        <Reveal as="p" className="v-small">Numeri illustrativi, con un incentivo del 40%. Ogni misura ha le sue percentuali, i suoi tetti e i suoi tempi.</Reveal>
      </div></section>

      <section className="v-sect s-gray"><div className="v-wrap">
        <Reveal as="h2">Da dove partiamo.</Reveal>
        <Reveal as="p" className="v-lede">Un settore alla volta, con pochi fornitori.</Reveal>
        <Reveal as="ul" className="s-for">{FOR.map((x) => <li key={x}>{x}</li>)}</Reveal>
      </div></section>

      <section className="v-sect"><div className="v-wrap">
        <Reveal as="h2">Nessuna promessa facile.</Reveal>
        <Reveal as="p" className="v-lede">Un incentivo possibile non è un incentivo ottenuto. Diremo sempre a che punto è ogni impresa.</Reveal>
        <Reveal as="ol" className="s-stages">{STAGES.map((x) => <li key={x}><i />{x}</li>)}</Reveal>
        <div className="s-no">
          {['Nessun finanziamento garantito', 'Nessun acquisto gratuito', 'I clienti degli studi non diventano contatti per i fornitori'].map((x) => <Reveal key={x}>{x}</Reveal>)}
        </div>
      </div></section>

      <section className="s-end"><div className="v-wrap">
        <Reveal as="h2">Supply non è ancora attivo.<br />Professional sì.</Reveal>
        <Reveal className="v-ctas"><button className="v-cta big" onClick={onHome}>Torna a QUANTO<ArrowRight size={15} /></button></Reveal>
      </div></section>
    </div>
  )
}

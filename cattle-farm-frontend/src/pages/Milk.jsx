import { useState, useEffect } from 'react'
import { AlertTriangle, BarChart3, CircleCheck, CircleX, Microscope, Milk as MilkIcon } from 'lucide-react'
import { healthAPI, milkAPI } from '../services/api'

const PARAMS = [
  { key:'fat_percent',    label:'Fat %',               ph:'4.2',  hint:'Configured range: 3.5–6.0', min:0, max:20 },
  { key:'snf_percent',    label:'SNF %',               ph:'8.5',  hint:'Configured range: 8.0–9.0', min:0, max:20 },
  { key:'ph_level',       label:'pH Level',            ph:'6.7',  hint:'Configured range: 6.6–6.8', min:0, max:14 },
  { key:'temperature',    label:'Collection Temp °C',  ph:'8',    hint:'Configured maximum: 10°C', min:-20, max:100 },
  { key:'adulteration',   label:'Adulteration Sensor', ph:'0.05', hint:'Configured maximum: 0.15', min:0, max:1 },
  { key:'bacteria_count', label:'Bacteria (k CFU/ml)', ph:'50',   hint:'Configured maximum: 100', min:0, max:1000000 },
]

const STAT_ITEMS = [
  { key:'total',       label:'Screened samples',          Icon:Microscope, color:'var(--blue)' },
  { key:'pass_rate',   label:'Checks within ranges',      Icon:CircleCheck, color:'var(--green)', suffix:'%' },
  { key:'avg_purity',  label:'Average readings in range', Icon:BarChart3, color:'var(--amber)', suffix:'%' },
]

export default function Milk() {
  const [tab, setTab]         = useState('test')
  const [form, setForm]       = useState({ fat_percent:'', snf_percent:'', ph_level:'', temperature:'', adulteration:'', bacteria_count:'' })
  const [result, setResult]   = useState(null)
  const [loading, setLoading] = useState(false)
  const [tests, setTests]     = useState([])
  const [cattle, setCattle]     = useState([])
  const [cattleError, setCattleError] = useState('')
  const [stats, setStats]     = useState(null)
  const [formError, setFormError] = useState('')
  useEffect(() => {
    milkAPI.getTests().then(r => setTests(r.data)).catch(() => {})
    milkAPI.getStats().then(r => setStats(r.data)).catch(() => {})
    healthAPI.getCattle()
      .then(r => setCattle(r.data))
      .catch(() => setCattleError('Animal tags could not be loaded; test records are shown by ID.'))
  }, [])

  const cattleById = new Map(cattle.map(animal => [animal.id, animal]))

  const runTest = async () => {
    if (PARAMS.some(({ key }) => form[key] === '')) {
      setFormError('Enter all six measured values before running the screening.')
      return
    }
    setFormError('')
    setLoading(true); setResult(null)
    try {
      const r = await milkAPI.runTest({
        fat_percent:    Number(form.fat_percent),
        snf_percent:    Number(form.snf_percent),
        ph_level:       Number(form.ph_level),
        temperature:    Number(form.temperature),
        adulteration:   Number(form.adulteration),
        bacteria_count: Number(form.bacteria_count),
      })
      setResult(r.data)
      milkAPI.getTests().then(r => setTests(r.data)).catch(() => {})
      milkAPI.getStats().then(r => setStats(r.data)).catch(() => {})
    } catch(e) { setFormError(e.response?.data?.detail || 'Could not save this screening. Check the connection and try again.') }
    finally { setLoading(false) }
  }

  const withinRanges = result?.verdict === 'pass'

  return (
    <div style={{ padding: 'clamp(1rem,3vw,2rem)', maxWidth: 1160, margin: '0 auto' }}>

      {/* ── Page Header ── */}
      <div style={{ marginBottom: '2rem' }} className="animate-fade-up">
        <h1 className="font-display" style={{
          fontSize: 'clamp(26px,4.5vw,36px)',
          fontWeight: 800, color: 'var(--text)',
          letterSpacing: '-0.027em', lineHeight: 1.08, marginBottom: '0.6rem',
        }}>
          Milk quality screening
        </h1>
        <p style={{ fontSize: 14, color: 'var(--text2)' }}>
          Compare measured values with configurable reference ranges. This is not a lab test or certification.
        </p>
      </div>

      {/* ── Stats row (LP feature-grid style) ── */}
      {stats && (
        <div style={{
          display: 'grid', gridTemplateColumns: 'repeat(3,1fr)',
          gap: 1,
          background: 'rgba(255,255,255,0.04)',
          borderRadius: 16, overflow: 'hidden',
          border: '1px solid var(--border)',
          marginBottom: '1.75rem',
        }} className="animate-fade-up">
          {STAT_ITEMS.map(({ key, label, Icon, color, suffix='' }, i) => (
            <div key={key} style={{
              background: 'var(--card)',
              padding: '1.6rem 1.5rem',
              borderRight: i < 2 ? '1px solid var(--border)' : 'none',
              display: 'flex', alignItems: 'center', gap: 16,
            }}>
              <div style={{
                width: 48, height: 48, borderRadius: 12,
                background: `color-mix(in srgb, ${color} 12%, transparent)`,
                border: `1px solid color-mix(in srgb, ${color} 22%, transparent)`,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                color, flexShrink: 0,
              }}>
                <Icon size={22} strokeWidth={1.8} aria-hidden="true" />
              </div>
              <div>
                <p style={{ fontSize: 26, fontWeight: 800, color, fontFamily: 'Syne,sans-serif', lineHeight: 1.1 }}>
                  {stats[key]}{suffix}
                </p>
                <p style={{ fontSize: 12, color: 'var(--text3)', marginTop: 3 }}>{label}</p>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ── Tabs ── */}
      <div style={{ display: 'flex', gap: 8, marginBottom: '1.75rem' }}>
        {[['test','Quality screening'],['history','Test history']].map(([id,label]) => (
          <button key={id} onClick={() => setTab(id)} className={`module-tab${tab===id?' active':''}`}>
            {label}
          </button>
        ))}
      </div>

      {/* ══ TEST ══ */}
      {tab === 'test' && (
        <div style={{ display:'grid', gridTemplateColumns:'repeat(auto-fit,minmax(320px,1fr))', gap:'1.5rem' }}
             className="animate-fade-up">

          {/* Input */}
          <div className="card" style={{ padding:'1.75rem' }}>
            <p className="section-tag">Parameters</p>
            <h3 className="font-display" style={{ fontSize:17, fontWeight:700, color:'var(--text)', marginBottom:'1.5rem' }}>
              Enter Milk Data
            </h3>
            <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:12, marginBottom:20 }}>
              {PARAMS.map(({ key, label, ph, hint, min, max }) => (
                <div key={key}>
                  <label style={{ fontSize:10 }}>{label}</label>
                  <input type="number" min={min} max={max} step="any" required placeholder={ph}
                    value={form[key]} onChange={e => setForm({...form,[key]:e.target.value})} />
                  <p style={{ fontSize:10, color:'var(--text3)', marginTop:3 }}>{hint}</p>
                </div>
              ))}
            </div>
            <button className="btn-primary" style={{ width:'100%', justifyContent:'center', padding:'11px 20px' }}
              onClick={runTest} disabled={loading}>
              {loading ? 'Checking readings…' : 'Compare readings with ranges'}
            </button>
            {formError && <p role="alert" style={{ color:'var(--red)', fontSize:13, marginTop:12 }}>{formError}</p>}
          </div>

          {/* Result */}
          <div className="card" style={{ padding:'1.75rem' }}>
            {result ? (
              <div>
                {/* Verdict banner */}
                <div style={{
                  display:'flex', alignItems:'center', gap:16, marginBottom:20,
                  padding:'16px 18px', borderRadius:12,
                  background: withinRanges ? 'var(--green-dim)' : 'var(--amber-dim)',
                  border: `1px solid ${withinRanges ? 'rgba(47,143,124,0.22)' : 'rgba(193,117,46,0.22)'}`,
                }}>
                  <div style={{ color: withinRanges ? 'var(--green)' : 'var(--amber)' }}>
                    {withinRanges
                      ? <CircleCheck size={42} strokeWidth={1.8} aria-hidden="true" />
                      : <AlertTriangle size={42} strokeWidth={1.8} aria-hidden="true" />}
                  </div>
                  <div>
                    <p style={{
                      fontSize:22, fontWeight:800, fontFamily:'Syne,sans-serif',
                      color: withinRanges ? 'var(--green)' : 'var(--amber)', letterSpacing:'-0.02em',
                    }}>
                      {withinRanges ? 'WITHIN RANGES' : 'FOLLOW-UP NEEDED'}
                    </p>
                    <p style={{ fontSize:12.5, color:'var(--text2)', marginTop:2 }}>
                      Readings in range: <strong style={{ color: withinRanges ? 'var(--green)' : 'var(--amber)' }}>{result.purity_score}%</strong>
                    </p>
                  </div>
                </div>

                {/* Share of readings within the configured ranges */}
                <div style={{ height:10, background:'var(--border)', borderRadius:5, overflow:'hidden', marginBottom:18 }}>
                  <div style={{
                    height:'100%', borderRadius:5,
                    width:`${result.purity_score}%`,
                    background: withinRanges ? 'var(--green)' : 'var(--amber)',
                    transition:'width 1.1s cubic-bezier(0.16,1,0.3,1)',
                  }} />
                </div>

                {/* Issues */}
                {result.issues?.length > 0 && (
                  <div style={{ marginBottom:16 }}>
                    <p style={{ fontSize:10.5, color:'var(--text3)', marginBottom:8, letterSpacing:'0.08em', fontFamily:'JetBrains Mono,monospace' }}>
                      READINGS TO CHECK
                    </p>
                    {result.issues.map((issue, i) => (
                      <div key={i} style={{
                        padding:'9px 13px', borderRadius:9,
                        background:'var(--amber-dim)', border:'1px solid rgba(193,117,46,0.2)', marginBottom:6,
                      }}>
                        <p style={{ display:'flex', alignItems:'flex-start', gap:7, fontSize:12.5, color:'var(--amber)' }}>
                          <AlertTriangle size={15} style={{ flexShrink:0, marginTop:2 }} aria-hidden="true" />
                          {issue}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                <p style={{ color:'var(--text2)', fontSize:12, lineHeight:1.6 }}>
                  Screening only. This result is not a laboratory analysis or regulatory certificate.
                </p>

                <p style={{ fontSize:13, color: withinRanges ? 'var(--green)' : 'var(--amber)', marginBottom:18, lineHeight:1.7 }}>
                  {result.message}
                </p>

                {result.certificate && (
                  <a href={milkAPI.certUrl(result.test_id)} target="_blank" rel="noreferrer"
                    className="btn-primary"
                    style={{ display:'flex', alignItems:'center', justifyContent:'center', gap:8, textDecoration:'none', width:'100%', padding:'11px 20px' }}>
                    Download screening report
                  </a>
                )}

              </div>
            ) : (
              <div style={{ display:'flex', flexDirection:'column', alignItems:'center', justifyContent:'center', height:340 }}>
                <div style={{
                  width:80, height:80, borderRadius:'50%',
                  background:'var(--purple-dim)', border:'1px solid rgba(139,90,140,0.22)',
                  display:'flex', alignItems:'center', justifyContent:'center',
                  color:'var(--purple)', marginBottom:18,
                }}>
                  <MilkIcon size={38} strokeWidth={1.7} aria-hidden="true" />
                </div>
                <p style={{ color:'var(--text)', fontSize:15, fontWeight:600, fontFamily:'Syne,sans-serif' }}>Ready to test</p>
                <p style={{ color:'var(--text3)', fontSize:12.5, marginTop:6, textAlign:'center', lineHeight:1.6 }}>
                  Enter measured values<br/>to compare with the screening ranges
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ══ HISTORY ══ */}
      {tab === 'history' && (
        <div className="animate-fade-up" style={{ display:'flex', flexDirection:'column', gap:10 }}>
          {cattleError && <p role="alert" style={{ color:'var(--amber)' }}>{cattleError}</p>}
          {tests.length === 0 && (
            <div className="card">
              <div className="empty-state">
                <div className="empty-icon"><Microscope size={38} strokeWidth={1.7} aria-hidden="true" /></div>
                <p>No tests yet</p>
                <small>Run your first milk analysis above</small>
              </div>
            </div>
          )}
          {tests.map(t => {
            const pass = t.verdict === 'pass'
            return (
              <div key={t.id} className="card card-hover" style={{
                padding:'1.1rem 1.4rem',
                display:'flex', alignItems:'center',
                justifyContent:'space-between', flexWrap:'wrap', gap:10,
              }}>
                <div style={{ display:'flex', alignItems:'center', gap:16 }}>
                  <div style={{
                    width:44, height:44, borderRadius:10, flexShrink:0,
                    background: pass ? 'var(--green-dim)' : 'var(--amber-dim)',
                    border: `1px solid ${pass ? 'rgba(47,143,124,0.2)' : 'rgba(193,117,46,0.2)'}`,
                    display:'flex', alignItems:'center', justifyContent:'center',
                    color: pass ? 'var(--green)' : 'var(--amber)',
                  }}>
                    {pass
                      ? <CircleCheck size={20} strokeWidth={1.8} aria-hidden="true" />
                      : <CircleX size={20} strokeWidth={1.8} aria-hidden="true" />}
                  </div>
                  <div>
                    <p style={{ fontWeight:600, color:'var(--text)', fontSize:13.5 }}>
                      Test #{t.id}
                      <span style={{ fontFamily:'JetBrains Mono,monospace', fontSize:11, color:'var(--text3)', marginLeft:10 }}>
                        In range: {t.purity_score}%
                      </span>
                    </p>
                    <p style={{ fontSize:11.5, color:'var(--text3)', marginTop:3 }}>
                      Fat {t.fat_percent}% · SNF {t.snf_percent}% · pH {t.ph_level}
                    </p>
                    <p style={{ fontSize:11.5, color:'var(--text3)', marginTop:3 }}>
                      {t.cattle_id
                        ? `Animal: ${cattleById.get(t.cattle_id)?.tag_number || `#${t.cattle_id}`}`
                        : 'Unlinked animal'}
                    </p>
                  </div>
                </div>
                <div style={{ display:'flex', alignItems:'center', gap:10 }}>
                  <span className={`badge ${pass ? 'badge-green' : 'badge-amber'}`}>
                    {pass ? 'Within ranges' : 'Check readings'}
                  </span>
                  {t.certificate_path && (
                    <a href={milkAPI.certUrl(t.id)} target="_blank" rel="noreferrer"
                      className="btn-ghost" style={{ fontSize:12.5, padding:'6px 14px', textDecoration:'none' }}>
                      Screening report
                    </a>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
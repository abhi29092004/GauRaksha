import { useCallback, useState, useEffect } from 'react'
import { Activity, HeartPulse, PawPrint, UserPlus } from 'lucide-react'
import { healthAPI } from '../services/api'

const TABS = [
  { id:'list', label:'All Cattle', Icon:PawPrint },
  { id:'predict', label:'Health check', Icon:HeartPulse },
  { id:'mobility', label:'Mobility screen', Icon:Activity },
  { id:'register', label:'Register animal', Icon:UserPlus },
]

const STATUS_META = {
  low:    { badge: 'badge-green', label: 'Lower signal', color: 'var(--green)', bg: 'var(--green-dim)', border: 'rgba(47,143,124,0.2)' },
  medium: { badge: 'badge-amber', label: 'Review',       color: 'var(--amber)', bg: 'var(--amber-dim)', border: 'rgba(193,117,46,0.2)' },
  high:   { badge: 'badge-red',   label: 'Urgent review',color: 'var(--red)',   bg: 'var(--red-dim)',   border: 'rgba(193,68,58,0.2)' },
}

const VITAL_FIELDS = [
  { key:'temperature',      label:'Temperature',      unit:'°C',     ph:'38.5', hint:'Enter a measured value', min:34, max:43 },
  { key:'heart_rate',       label:'Heart Rate',       unit:'bpm',    ph:'55',   hint:'Beats per minute', min:10, max:200 },
  { key:'respiratory_rate', label:'Respiratory Rate', unit:'br/min', ph:'25',   hint:'Breaths per minute', min:1, max:120 },
  { key:'milk_yield',       label:'Milk Yield',       unit:'L/day',  ph:'10',   hint:'Daily recorded volume', min:0, max:100 },
  { key:'body_condition',   label:'Body Condition',   unit:'1–5',    ph:'3',    hint:'Score from 1 to 5', min:1, max:5 },
  { key:'activity_level',   label:'Activity Level',   unit:'0–10',   ph:'6',    hint:'Farm scale from 0 to 10', min:0, max:10 },
]

const formatRecordDate = value => {
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? 'Date unavailable'
    : new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

const formatReading = value => value == null ? '—' : Number(value).toFixed(1)

export default function Health() {
  const [tab, setTab]         = useState('list')
  const [cattle, setCattle]   = useState([])
  const [result, setResult]   = useState(null)
  const [loading, setLoading] = useState(false)
  const [pageError, setPageError] = useState('')
  const [healthRecords, setHealthRecords] = useState([])
  const [historyLoading, setHistoryLoading] = useState(true)
  const [historyError, setHistoryError] = useState('')
  const [search, setSearch]   = useState('')
  const [newCow, setNewCow]   = useState({ tag_number:'', name:'', breed:'HF Cross', age_years:'', weight_kg:'', farm_node:'node_1' })
  const [form, setForm]       = useState({ cattle_id:'', temperature:'', heart_rate:'', respiratory_rate:'', milk_yield:'', body_condition:'', activity_level:'' })

  const loadRecentRecords = useCallback(async () => {
    setHistoryLoading(true)
    try {
      const response = await healthAPI.getRecentRecords()
      setHealthRecords(response.data)
      setHistoryError('')
    } catch (error) {
      setHistoryError(error.response?.data?.detail || 'Recent screening values could not be loaded. Check your connection and try again.')
    } finally {
      setHistoryLoading(false)
    }
  }, [])

  useEffect(() => {
    healthAPI.getCattle().then(r => setCattle(r.data)).catch(() => setCattle([]))
    loadRecentRecords()
  }, [loadRecentRecords])

  const filtered = cattle.filter(c =>
    c.tag_number?.toLowerCase().includes(search.toLowerCase()) ||
    c.name?.toLowerCase().includes(search.toLowerCase())
  )

  const registerCow = async () => {
    if (!newCow.tag_number) return alert('Tag number is required')
    try {
      await healthAPI.createCattle({ ...newCow, age_years: parseFloat(newCow.age_years)||3, weight_kg: parseFloat(newCow.weight_kg)||350 })
      const r = await healthAPI.getCattle()
      setCattle(r.data)
      setNewCow({ tag_number:'', name:'', breed:'HF Cross', age_years:'', weight_kg:'', farm_node:'node_1' })
      setTab('list')
    } catch(e) { alert(e.response?.data?.detail || 'Error registering') }
  }

  const predict = async () => {
    if (!form.cattle_id) return alert('Select an animal first')
    if (VITAL_FIELDS.some(({ key }) => form[key] === '')) {
      setPageError('Enter all six measured values before saving the screening record.')
      return
    }
    setPageError('')
    setLoading(true); setResult(null)
    try {
      const r = await healthAPI.predict({
        cattle_id:        parseInt(form.cattle_id),
        temperature:      Number(form.temperature),
        heart_rate:       Number(form.heart_rate),
        respiratory_rate: Number(form.respiratory_rate),
        milk_yield:       Number(form.milk_yield),
        body_condition:   Number(form.body_condition),
        activity_level:   Number(form.activity_level),
      })
      setResult(r.data)
      await loadRecentRecords()
    } catch(e) { setPageError(e.response?.data?.detail || 'Could not save this screening. Check the connection and try again.') }
    finally { setLoading(false) }
  }

  const meta = result ? (STATUS_META[result.risk_label] || STATUS_META.low) : null

  return (
    <div style={{ padding: 'clamp(1rem,3vw,2rem)', maxWidth: 1160, margin: '0 auto' }}>

      {/* ── Page Header ── */}
      <div style={{ marginBottom: '2rem' }} className="animate-fade-up">
        <h1 className="font-display" style={{
          fontSize: 'clamp(26px,4.5vw,36px)',
          fontWeight: 800, color: 'var(--text)',
          letterSpacing: '-0.027em', lineHeight: 1.08,
          marginBottom: '0.6rem',
        }}>
          Animal health
        </h1>
        <p style={{ fontSize: 14, color: 'var(--text2)' }}>
          Record observations, review screening signals, and keep each animal’s history together.
        </p>
      </div>

      {/* ── Tabs ── */}
      <div style={{ display: 'flex', gap: 8, marginBottom: '1.75rem', flexWrap: 'wrap' }}>
        {TABS.map(({ id, label, Icon }) => (
          <button key={id} onClick={() => setTab(id)} className={`module-tab${tab===id?' active':''}`}
            style={{ display:'inline-flex', alignItems:'center', gap:7 }}>
            <Icon size={15} strokeWidth={1.8} aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>

      {/* ══ ALL CATTLE ══ */}
      {tab === 'list' && (
        <div className="animate-fade-up">
          <div style={{ display: 'flex', gap: 10, marginBottom: '1.25rem', flexWrap: 'wrap', alignItems: 'center' }}>
            <input
              style={{ maxWidth: 280 }}
              placeholder="Search by tag or name…"
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
            <button className="btn-primary" onClick={() => setTab('register')}>+ Register Animal</button>
          </div>

          {filtered.length === 0 ? (
            <div className="card">
              <div className="empty-state">
                <div className="empty-icon"><PawPrint size={38} strokeWidth={1.7} aria-hidden="true" /></div>
                <p>No cattle found</p>
                <small>Register your first animal to get started</small>
                <button className="btn-primary" style={{ marginTop: 12 }} onClick={() => setTab('register')}>
                  Register first animal →
                </button>
              </div>
            </div>
          ) : (
            <div className="card" style={{ overflowX: 'auto' }}>
              <table>
                <thead>
                  <tr>
                    {['Tag','Name','Breed','Age','Weight','Node','Status'].map(h => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {filtered.map(c => (
                    <tr key={c.id}>
                      <td>
                        <span style={{ fontFamily:'JetBrains Mono,monospace', fontSize:11.5, color:'var(--text)', fontWeight:500 }}>
                          {c.tag_number}
                        </span>
                      </td>
                      <td style={{ fontWeight:500, color:'var(--text)' }}>{c.name || '—'}</td>
                      <td>{c.breed}</td>
                      <td>{c.age_years}y</td>
                      <td>{c.weight_kg} kg</td>
                      <td><span className="badge badge-blue">{c.farm_node}</span></td>
                      <td><span className="badge badge-green">Active</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <section className="card" aria-labelledby="health-records-title" style={{ marginTop: 18, padding: '1.25rem' }}>
            <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', flexWrap:'wrap', gap:12, marginBottom:12 }}>
              <div>
                <h2 id="health-records-title" className="font-display" style={{ color:'var(--text)', fontSize:17, fontWeight:700 }}>
                  Recent screening records
                </h2>
                <p style={{ color:'var(--text2)', fontSize:12.5, marginTop:4 }}>
                  Recorded readings and the configured rule-based signal; not a diagnosis.
                </p>
              </div>
              <button type="button" className="btn-ghost" onClick={loadRecentRecords} disabled={historyLoading}>
                {historyLoading ? 'Refreshing…' : 'Refresh records'}
              </button>
            </div>
            {historyError && <p role="alert" style={{ color:'var(--red)', marginBottom:12 }}>{historyError}</p>}
            {historyLoading ? (
              <p role="status" style={{ color:'var(--text2)' }}>Loading screening records…</p>
            ) : healthRecords.length === 0 ? (
              !historyError && <p style={{ color:'var(--text2)' }}>No health readings have been recorded yet.</p>
            ) : (
              <div style={{ overflowX:'auto' }}>
                <table aria-label="Recent health screening records">
                  <thead>
                    <tr>
                      {['Recorded', 'Animal', 'Temp °C', 'Heart bpm', 'Breathing/min', 'Milk L/day', 'Signal'].map(label => (
                        <th key={label}>{label}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {healthRecords.map(record => {
                      const status = STATUS_META[record.risk_label] || { badge:'badge-amber', label:'Review' }
                      return (
                        <tr key={record.id}>
                          <td>{formatRecordDate(record.recorded_at)}</td>
                          <td>
                            <strong>{record.tag_number}</strong>
                            {record.animal_name && <span style={{ display:'block', color:'var(--text3)', fontSize:11 }}>{record.animal_name}</span>}
                          </td>
                          <td>{formatReading(record.temperature)}</td>
                          <td>{formatReading(record.heart_rate)}</td>
                          <td>{formatReading(record.respiratory_rate)}</td>
                          <td>{formatReading(record.milk_yield)}</td>
                          <td><span className={`badge ${status.badge}`}>{status.label}</span></td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}

      {/* ══ PREDICTION ══ */}
      {tab === 'predict' && (
        <div style={{ display:'grid', gridTemplateColumns:'repeat(auto-fit,minmax(320px,1fr))', gap:'1.5rem' }}
             className="animate-fade-up">

          {/* Input form */}
          <div className="card" style={{ padding:'1.75rem' }}>
            <p className="section-tag">Vital Signs</p>
            <h3 className="font-display" style={{ fontSize:17, fontWeight:700, color:'var(--text)', marginBottom:'1.5rem' }}>
              Input Parameters
            </h3>

            <div style={{ marginBottom:18 }}>
              <label htmlFor="health-cattle">Select Animal</label>
              <select id="health-cattle" value={form.cattle_id} onChange={e => setForm({...form, cattle_id:e.target.value})}>
                <option value="">— choose animal —</option>
                {cattle.map(c => <option key={c.id} value={c.id}>{c.tag_number}{c.name?` — ${c.name}`:''}</option>)}
              </select>
            </div>

            <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:12, marginBottom:20 }}>
              {VITAL_FIELDS.map(({ key, label, unit, ph, hint, min, max }) => (
                <div key={key}>
                  <label htmlFor={`health-${key}`} style={{ fontSize:11 }}>
                    {label} <span style={{ color:'var(--green)', opacity:0.65 }}>({unit})</span>
                  </label>
                  <input id={`health-${key}`} type="number" min={min} max={max} step="any" required placeholder={ph}
                    value={form[key]} onChange={e => setForm({...form,[key]:e.target.value})} />
                  <p style={{ fontSize:11, color:'var(--text2)', marginTop:3 }}>{hint}</p>
                </div>
              ))}
            </div>

            <button className="btn-primary" style={{ width:'100%', justifyContent:'center', padding:'11px 20px' }}
              onClick={predict} disabled={loading}>
              {loading
                ? <><span className="animate-spin" style={{ display:'inline-block', width:14, height:14, border:'2px solid rgba(4,18,9,0.3)', borderTop:'2px solid #17140a', borderRadius:'50%' }} /> Analysing…</>
                : 'Save readings & screen'}
            </button>
            {pageError && <p role="alert" style={{ color:'var(--red)', fontSize:13, marginTop:12 }}>{pageError}</p>}
          </div>

          {/* Result */}
          <div className="card" style={{ padding:'1.75rem' }}>
            {result ? (
              <div>
                {/* Header */}
                <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom:20 }}>
                  <div>
                    <p className="section-tag">Prediction Result</p>
                    <h3 className="font-display" style={{ fontSize:17, fontWeight:700, color:'var(--text)' }}>
                      {result.tag_number}
                    </h3>
                  </div>
                  <div style={{
                    padding:'6px 16px', borderRadius:24,
                    background: meta.bg, border:`1px solid ${meta.border}`,
                    fontSize:12.5, fontWeight:700, color:meta.color,
                    fontFamily:'JetBrains Mono,monospace', letterSpacing:'0.05em',
                  }}>
                    {meta.label}
                  </div>
                </div>

                {/* Risk bar */}
                <p style={{ fontSize:10.5, color:'var(--text3)', marginBottom:8, letterSpacing:'0.08em', fontFamily:'JetBrains Mono,monospace' }}>SCREENING SIGNAL</p>
                <div style={{ height:10, background:'var(--border)', borderRadius:5, overflow:'hidden', marginBottom:6 }}>
                  <div style={{
                    height:'100%', borderRadius:5,
                    width:`${result.risk_score * 100}%`,
                    background: meta.color,
                    transition:'width 1.1s cubic-bezier(0.16,1,0.3,1)',
                  }} />
                </div>
                <p style={{ textAlign:'right', fontSize:12, fontFamily:'JetBrains Mono,monospace', marginBottom:18, color:meta.color }}>
                  {Math.round(result.risk_score * 100)}% signal
                </p>

                {/* Advice */}
                <div style={{
                  padding:'14px 16px', borderRadius:10,
                  background: meta.bg, border:`1px solid ${meta.border}`,
                  marginBottom:18,
                }}>
                  <p style={{ fontSize:13, lineHeight:1.7, color:meta.color }}>
                    {result.advice}
                  </p>
                </div>

                {/* ML probabilities */}
                {result.probabilities && (
                  <div>
                    <p style={{ fontSize:10.5, color:'var(--text3)', marginBottom:10, letterSpacing:'0.08em', fontFamily:'JetBrains Mono,monospace' }}>
                      Model class scores (not calibrated probabilities)
                    </p>
                    {Object.entries(result.probabilities).map(([label, prob]) => {
                      const c = label==='high'?'var(--red)':label==='medium'?'var(--amber)':'var(--green)'
                      return (
                        <div key={label} style={{ display:'flex', alignItems:'center', gap:10, marginBottom:9 }}>
                          <span style={{ width:58, fontSize:11.5, color:'var(--text3)', textTransform:'capitalize', fontFamily:'JetBrains Mono,monospace' }}>{label}</span>
                          <div style={{ flex:1, height:6, background:'var(--border)', borderRadius:3, overflow:'hidden' }}>
                            <div style={{ height:'100%', borderRadius:3, width:`${prob*100}%`, background:c, transition:'width 0.9s ease' }} />
                          </div>
                          <span style={{ width:36, fontSize:11, fontFamily:'JetBrains Mono,monospace', color:'var(--text3)', textAlign:'right' }}>
                            {Math.round(prob*100)}%
                          </span>
                        </div>
                      )
                    })}
                  </div>
                )}

                <p style={{ fontSize:10.5, color:'var(--text3)', marginTop:14, fontFamily:'JetBrains Mono,monospace' }}>
                  {result.model_used === 'rules' ? 'Fixed vital-sign rules' : 'Trained research model'} · screening only, not a diagnosis
                </p>
              </div>
            ) : (
              <div style={{ display:'flex', flexDirection:'column', alignItems:'center', justifyContent:'center', height:340 }}>
                <div style={{
                  width:80, height:80, borderRadius:'50%',
                  background:'var(--green-dim)', border:'1px solid rgba(47,143,124,0.2)',
                  display:'flex', alignItems:'center', justifyContent:'center',
                  marginBottom:18,
                }}>
                  <PawPrint size={38} strokeWidth={1.7} aria-hidden="true" />
                </div>
                <p style={{ color:'var(--text)', fontSize:15, fontWeight:600, fontFamily:'Syne,sans-serif' }}>Ready to record</p>
                <p style={{ color:'var(--text3)', fontSize:12.5, marginTop:6, textAlign:'center', lineHeight:1.6 }}>
                Select an animal and enter measured values<br/>to save a screening record
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ══ REGISTER ══ */}
      {tab === 'register' && (
        <div className="animate-fade-up" style={{ maxWidth:540 }}>
          <div className="card" style={{ padding:'1.75rem' }}>
            <p className="section-tag">Registration</p>
            <h3 className="font-display" style={{ fontSize:18, fontWeight:700, color:'var(--text)', marginBottom:'1.5rem' }}>
              Register New Animal
            </h3>

            <div style={{ display:'flex', flexDirection:'column', gap:14 }}>
              {[
                { key:'tag_number', label:'Tag Number *', ph:'C001' },
                { key:'name',       label:'Name',         ph:'Lakshmi' },
                { key:'breed',      label:'Breed',        ph:'HF Cross' },
                { key:'age_years',  label:'Age (years)',  ph:'3', type:'number' },
                { key:'weight_kg',  label:'Weight (kg)',  ph:'380', type:'number' },
              ].map(({ key, label, ph, type='text' }) => (
                <div key={key}>
                  <label>{label}</label>
                  <input type={type} placeholder={ph} value={newCow[key]}
                    onChange={e => setNewCow({...newCow,[key]:e.target.value})} />
                </div>
              ))}

              <div>
                <label>Farm Node</label>
                <select value={newCow.farm_node} onChange={e => setNewCow({...newCow, farm_node:e.target.value})}>
                  <option value="node_1">Node 1 — Main Farm</option>
                  <option value="node_2">Node 2 — East Field</option>
                </select>
              </div>

              <div style={{ display:'flex', gap:10, marginTop:4 }}>
                <button className="btn-ghost" style={{ flex:1 }} onClick={() => setTab('list')}>Cancel</button>
                <button className="btn-primary" style={{ flex:2, justifyContent:'center' }} onClick={registerCow}>
                  Register Animal
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
      {tab === 'mobility' && <MobilityPanel />}
    </div>
  )
}
const MOBILITY_FIELDS = [
  { key: 'lactation_number', label: 'Lactation number', unit: '1–9', min: 1, max: 9, step: 1 },
  { key: 'milk_yield_kg', label: 'Milk yield', unit: 'kg/day', min: 0, max: 100, step: 'any' },
  { key: 'body_condition_score', label: 'Body condition', unit: '1–5', min: 1, max: 5, step: 'any' },
  { key: 'mean_heart_rate_bpm', label: 'Mean heart rate', unit: 'bpm', min: 1, max: 200, step: 'any' },
  { key: 'rmssd_ms', label: 'RMSSD', unit: 'ms', min: 0, max: 1000, step: 'any' },
  { key: 'pnn50_percent', label: 'pNN50', unit: '%', min: 0, max: 100, step: 'any' },
  { key: 'lf_hf_ratio', label: 'LF/HF ratio', unit: '', min: 0, max: 1000, step: 'any' },
]

function MobilityPanel() {
  const [modelInfo, setModelInfo] = useState(null)
  const [form, setForm] = useState({})
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    healthAPI.getMobilityModel()
      .then(response => setModelInfo(response.data))
      .catch(e => setError(e.response?.data?.detail || 'Could not load model validation details.'))
  }, [])

  const submit = async event => {
    event.preventDefault()
    setError(''); setResult(null); setLoading(true)
    try {
      const payload = Object.fromEntries(
        MOBILITY_FIELDS.map(({ key }) => [key, Number(form[key])]),
      )
      if (Object.values(payload).some(value => !Number.isFinite(value))) {
        throw new Error('Enter all seven measured values.')
      }
      const response = await healthAPI.predictMobility(payload)
      setResult(response.data)
    } catch (e) {
      setError(e.response?.data?.detail || e.message || 'Screening could not be completed.')
    } finally { setLoading(false) }
  }

  const modelReady = modelInfo?.status === 'ready'

  return (
    <div className="animate-fade-up" style={{ maxWidth: 980 }}>
      <div className="card" style={{ padding: '1.5rem' }}>
        <h2 className="font-display" style={{ marginBottom: 8 }}>Mobility screening</h2>
        <p style={{ color: 'var(--text2)', fontSize: 13, lineHeight: 1.65, marginBottom: 18 }}>
          Enter measurements to estimate the locomotion score used in a published dairy study.
          This is a research screening estimate—not a diagnosis or a live sensor reading.
        </p>
        {modelInfo?.metrics && (
          <p style={{ color: 'var(--text3)', fontSize: 12, marginBottom: 18 }}>
            Validation: {modelInfo.metrics.validation.mae_score} score MAE across
            {` ${modelInfo.metrics.holdout_animals} `}held-out animals. Source: a single Hungarian dairy farm.
          </p>
        )}
        {!modelReady && (
          <p role="status" style={{ color: 'var(--amber)', fontSize: 13, marginBottom: 16 }}>
            {modelInfo?.status === 'validation_failed'
              ? 'The model did not pass its validation check and is disabled.'
              : modelInfo?.status === 'not_trained'
                ? 'The mobility model has not been trained yet.'
                : 'Loading model validation status…'}
          </p>
        )}
        <form onSubmit={submit}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(190px,1fr))', gap: 12 }}>
            {MOBILITY_FIELDS.map(({ key, label, unit, min, max, step }) => (
              <div key={key}>
                <label htmlFor={`mobility-${key}`}>{label}{unit ? ` (${unit})` : ''}</label>
                <input
                  id={`mobility-${key}`}
                  required
                  type="number"
                  min={min}
                  max={max}
                  step={step}
                  value={form[key] ?? ''}
                  onChange={event => setForm({ ...form, [key]: event.target.value })}
                />
              </div>
            ))}
          </div>
          <button className="btn-primary" type="submit" disabled={!modelReady || loading} style={{ marginTop: 18 }}>
            {loading ? 'Estimating…' : 'Estimate mobility score'}
          </button>
        </form>
        {error && <p role="alert" style={{ color: 'var(--red)', marginTop: 14 }}>{error}</p>}
        {result && (
          <div role="status" className="card" style={{ padding: 16, marginTop: 18 }}>
            <strong>Estimated locomotion score: {result.mobility_score} / 4</strong>
            <p style={{ color: 'var(--text2)', marginTop: 6 }}>
              Approximate range: {result.lower_estimate}–{result.upper_estimate} / 4
            </p>
            <small style={{ display: 'block', marginTop: 8, lineHeight: 1.6 }}>{result.note}</small>
          </div>
        )}
      </div>
    </div>
  )
}

import { useCallback, useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  Database,
  HeartPulse,
  LoaderCircle,
  Milk,
  PawPrint,
  Sprout,
  Stethoscope,
  TrendingUp,
  WalletCards,
} from 'lucide-react'
import { healthAPI, milkAPI, financeAPI, demoAPI } from '../services/api'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'
import dashboardFarmImage from '../assets/dash.png'

const MODULES = [
  {
    Icon: HeartPulse, tag: 'Animals', label: 'Animal health',
    sub: 'Observations · screening',
    desc: 'Keep animal records and review basic vital-sign screening signals.',
    tech: ['Health records', 'Vital signs'],
    color: '#2f8f7c', path: '/health',
    img: 'https://cattledaily.com/wp-content/uploads/2025/09/Cattle-Health-101.jpg',
  },
  {
    Icon: Stethoscope, tag: 'Vet', label: 'Vet care',
    sub: 'First-aid support · Nearby clinics',
    desc: 'Review first-aid steps and contact a listed veterinary clinic.',
    tech: ['Care guidance', 'Nearby clinics'],
    color: '#5a6fa5', path: '/vet',
    img: 'https://images.unsplash.com/photo-1500595046743-cd271d694d30?auto=format&fit=crop&w=700&q=80&crop=entropy',
  },
  {
    Icon: Milk, tag: 'Milk', label: 'Milk quality',
    sub: 'Measured values · screening',
    desc: 'Compare instrument readings with configured ranges; use a lab for certification.',
    tech: ['Quality checks'],
    color: '#8b5a8c', path: '/milk',
    img: 'https://images.unsplash.com/photo-1440428099904-c6d459a7e7b5?auto=format&fit=crop&w=700&q=80&crop=entropy',
  },
  {
    Icon: TrendingUp, tag: 'Finance', label: 'Farm finances',
    sub: 'Ledger · monthly report',
    desc: 'Track sales, costs, buyers, and profit from the records you enter.',
    tech: ['Ledger', 'P&L', 'Buyers'],
    color: '#c1752e', path: '/finance',
    img: 'https://www.shutterstock.com/image-photo/confident-male-farmer-touchpad-explaining-600w-1504965473.jpg',
  },
]

export default function Dashboard() {
  const navigate = useNavigate()
  const [health,  setHealth]  = useState(null)
  const [milk,    setMilk]    = useState(null)
  const [finance, setFinance] = useState(null)
  const [loading, setLoading] = useState(true)
  const [statsError, setStatsError] = useState('')
  const [sampleLoaded, setSampleLoaded] = useState(null)
  const [sampleLoading, setSampleLoading] = useState(false)
  const [sampleError, setSampleError] = useState('')

  const refreshStats = useCallback(async () => {
    setLoading(true)
    const results = await Promise.allSettled([
      healthAPI.getDashboard(),
      milkAPI.getStats(),
      financeAPI.getDashboard(),
    ])
    const [healthResult, milkResult, financeResult] = results
    if (healthResult.status === 'fulfilled') setHealth(healthResult.value.data)
    if (milkResult.status === 'fulfilled') setMilk(milkResult.value.data)
    if (financeResult.status === 'fulfilled') setFinance(financeResult.value.data)
    setStatsError(results.some(result => result.status === 'rejected')
      ? 'Some dashboard values could not be refreshed. Check your connection and try again.'
      : '')
    setLoading(false)
  }, [])

  useEffect(() => {
    refreshStats()
    demoAPI.getStatus()
      .then(response => setSampleLoaded(response.data.loaded))
      .catch(() => {
        setSampleLoaded(false)
        setSampleError('Sample-data status could not be checked. Try again or refresh the page.')
      })
  }, [refreshStats])

  const loadSampleData = async () => {
    setSampleError('')
    setSampleLoading(true)
    try {
      await demoAPI.loadSampleData()
      setSampleLoaded(true)
      await refreshStats()
    } catch (error) {
      setSampleError(error.response?.data?.detail || 'Sample data could not be added. Check your connection and try again.')
    } finally {
      setSampleLoading(false)
    }
  }

  const stats = [
    { Icon:PawPrint, label:'Total Cattle', value: loading ? '…' : (health?.total_cattle ?? 0), sub:'Active animals', color:'var(--green)' },
    { Icon:AlertTriangle, label:'Urgent health signals', value: loading ? '…' : (health?.high_risk ?? 0), sub:'Review records', color:'var(--red)' },
    { Icon:Milk, label:'Milk checks in range', value: loading ? '…' : `${milk?.pass_rate ?? 0}%`, sub:'Screening history', color:'var(--purple)' },
    { Icon:WalletCards, label:'Month Income', value: loading ? '…' : `₹${finance?.this_month?.income ?? 0}`, sub:'Gross earnings', color:'var(--amber)' },
  ]

  return (
    <div>
      {/* ══════ FULL-BLEED HERO ══════ */}
      <section style={st.hero}>
        <img
          src={dashboardFarmImage}
          alt="Dairy farm landscape"
          style={st.heroImg}
        />
        <div style={st.heroOverlay} />
        <div style={st.heroContent} className="animate-fade-up">
          <span style={st.badge}>
            <span style={st.badgeDot} />
            FARM OVERVIEW
          </span>
          <h1 style={st.title}>Your farm,<br />at a glance</h1>
          <p style={st.subtitle}>
            Keep animal records, review screening results, track milk readings,
            and manage farm transactions in one place.
          </p>
          <div style={st.actions}>
            <button style={st.btnPrimary} onClick={() => document.getElementById('dash-modules')?.scrollIntoView({ behavior:'smooth' })}>
              <Sprout size={16} aria-hidden="true" /> Explore Farm
            </button>
            <button style={st.btnSecondary} onClick={() => navigate('/health')}>
              Animal health
            </button>
          </div>
        </div>
      </section>

      {/* ══════ STAT CARDS — full width, sits right under the hero ══════ */}
      <div style={st.wrap}>
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit,minmax(200px,1fr))',
          gap: 12, marginTop: '-2.25rem', position: 'relative', zIndex: 2,
          marginBottom: '1.75rem',
        }} className="animate-fade-up">
          {stats.map(({ Icon, label, value, sub, color }) => (
            <div key={label} className="card stat-card" style={{ padding: '1.4rem', '--accent-color': color, boxShadow: 'var(--shadow)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 14 }}>
                <div style={{
                  width: 42, height: 42, borderRadius: 10,
                  background: `color-mix(in srgb, ${color} 12%, transparent)`,
                  border: `1px solid color-mix(in srgb, ${color} 24%, transparent)`,
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                }}>
                  <Icon size={20} strokeWidth={1.8} aria-hidden="true" />
                </div>
              </div>
              <p style={{
                fontSize: 28, fontWeight: 800, color,
                fontFamily: 'Syne, sans-serif', lineHeight: 1.1, marginBottom: 4,
              }}>
                {value}
              </p>
              <p style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--text)', marginBottom: 2 }}>{label}</p>
              <p style={{ fontSize: 11, color: 'var(--text3)' }}>{sub}</p>
            </div>
          ))}
        </div>

        {sampleLoaded === false && (
          <section className="dash-sample-panel" aria-labelledby="dash-sample-title">
            <div className="dash-sample-copy">
              <span className="dash-sample-icon" aria-hidden="true">
                <Database size={19} />
              </span>
              <div>
                <h2 id="dash-sample-title">Try a sample farm dataset</h2>
                <p>
                  Synthetic cattle, health readings, milk checks, sales, costs, and buyers help you explore the pages.
                  These are not real measurements or evidence of model accuracy; existing records stay unchanged.
                </p>
              </div>
            </div>
            <button type="button" className="dash-sample-button" onClick={loadSampleData} disabled={sampleLoading}>
              {sampleLoading
                ? <><LoaderCircle size={16} className="dash-sample-spinner" aria-hidden="true" /> Adding sample data…</>
                : <><Database size={16} aria-hidden="true" /> Add sample data</>}
            </button>
            {sampleError && <p className="dash-sample-error" role="alert">{sampleError}</p>}
          </section>
        )}
        {statsError && (
          <p role="alert" style={{ color: 'var(--red)', margin: '0 0 1.75rem' }}>
            {statsError}
          </p>
        )}

        {/* ── Middle Row ── */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(300px,1fr))', gap: 14, marginBottom: '1.75rem' }}>

          {/* Risk Breakdown */}
          <div className="card animate-fade-up" style={{ padding: '1.5rem' }}>
            <p className="section-tag">Latest records</p>
            <h3 className="font-display" style={{ fontSize: 16, fontWeight: 700, color: 'var(--text)', marginBottom: '1.25rem' }}>
              Health screening signals
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {[
                { label:'Lower signal',  value: health?.low_risk    ?? 0, color:'#2f8f7c', bg:'rgba(47,143,124,0.08)',   border:'rgba(47,143,124,0.18)' },
                { label:'Review',        value: health?.medium_risk ?? 0, color:'#c1752e', bg:'rgba(193,117,46,0.08)',   border:'rgba(193,117,46,0.18)' },
                { label:'Urgent review', value: health?.high_risk   ?? 0, color:'#c1443a', bg:'rgba(193,68,58,0.08)',    border:'rgba(193,68,58,0.18)'  },
              ].map(({ label, value, color, bg, border }) => (
                <div key={label} style={{
                  display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                  padding: '11px 14px', borderRadius: 10,
                  background: bg, border: `1px solid ${border}`,
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <div style={{ width: 6, height: 6, borderRadius: '50%', background: color, flexShrink: 0 }} />
                    <span style={{ fontSize: 13, color }}>{label}</span>
                  </div>
                  <span style={{ fontSize: 22, fontWeight: 800, color, fontFamily: 'Syne,sans-serif' }}>{value}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Chart */}
          <div className="card animate-fade-up" style={{ padding: '1.5rem' }}>
            <p className="section-tag">Last seven days</p>
            <h3 className="font-display" style={{ fontSize: 16, fontWeight: 700, color: 'var(--text)', marginBottom: '1.25rem' }}>
              Recorded milk sales (litres)
            </h3>
            <ResponsiveContainer width="100%" height={165}>
              {finance?.daily_milk_sales?.some(day => day.litres > 0) ? <AreaChart
                data={finance.daily_milk_sales.map(day => ({
                  ...day,
                  day: new Date(`${day.date}T00:00:00`).toLocaleDateString(undefined, { weekday: 'short' }),
                }))}
                margin={{ top: 4, right: 0, bottom: 0, left: -20 }}>
                <defs>
                  <linearGradient id="milkGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor="#2f8f7c" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#2f8f7c" stopOpacity={0}   />
                  </linearGradient>
                </defs>
                <XAxis dataKey="day" tick={{ fill:'var(--text3)', fontSize:11, fontFamily:'JetBrains Mono,monospace' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill:'var(--text3)', fontSize:10 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background:'rgba(15,26,18,0.96)', border:'1px solid rgba(47,143,124,0.2)', borderRadius:10, fontSize:12 }}
                  labelStyle={{ color:'var(--text3)', fontFamily:'JetBrains Mono,monospace' }}
                  itemStyle={{ color:'#2f8f7c' }}
                />
                <Area type="monotone" dataKey="litres" stroke="#2f8f7c" strokeWidth={2.5} fill="url(#milkGrad)" dot={false} name="Litres sold" />
              </AreaChart> : (
                <div style={{ height:165, display:'grid', placeItems:'center', color:'var(--text3)', textAlign:'center', fontSize:13 }}>
                  Milk sales recorded in Finance will appear here.
                </div>
              )}
            </ResponsiveContainer>
          </div>
        </div>

        {/* ── Module Cards, each with a photo + one-line description, linked to its page ── */}
        <div id="dash-modules" style={{ marginBottom: '1rem', scrollMarginTop: 'calc(var(--topnav-h) + 12px)' }}>
          <p style={{
            fontFamily: 'JetBrains Mono,monospace', fontSize: 10.5,
            color: 'var(--green)', letterSpacing: '0.13em',
            textTransform: 'uppercase', marginBottom: '0.6rem',
          }}>Platform Modules</p>
          <h2 className="font-display" style={{
            fontSize: 'clamp(18px,3vw,24px)', fontWeight: 800,
            color: 'var(--text)', letterSpacing: '-0.022em',
            marginBottom: '1.25rem',
          }}>
            Farm management tools
          </h2>
        </div>

        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit,minmax(230px,1fr))',
          gap: 16, marginBottom: '2.5rem',
        }} className="animate-fade-up">
          {MODULES.map(({ Icon, ...m }) => (
            <div
              key={m.path}
              className="dash-module-card"
              role="link"
              tabIndex={0}
              aria-label={`Open ${m.label}`}
              style={{ borderRadius: 16, overflow: 'hidden', border: '1px solid var(--border)', background: 'var(--card)', cursor: 'pointer' }}
              onClick={() => navigate(m.path)}
              onKeyDown={event => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  navigate(m.path)
                }
              }}
            >
              {/* Photo */}
              <div style={{ position: 'relative', height: 118, overflow: 'hidden' }}>
                <img src={m.img} alt={m.label} className="dash-module-img" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                <div style={{ position: 'absolute', inset: 0, background: `linear-gradient(180deg, transparent 40%, ${m.color}30 100%)` }} />
                <span style={{
                  position: 'absolute', top: 10, left: 10,
                  width: 34, height: 34, borderRadius: 9,
                  background: 'rgba(18,32,27,0.55)', backdropFilter: 'blur(6px)',
                  border: `1px solid color-mix(in srgb, ${m.color} 45%, transparent)`,
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  color: 'var(--text)',
                }}>
                  <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
                </span>
              </div>

              {/* Body */}
              <div style={{ padding: '1.25rem 1.3rem' }}>
                <p style={{
                  fontFamily: 'JetBrains Mono,monospace',
                  fontSize: 10, color: m.color,
                  letterSpacing: '0.1em', textTransform: 'uppercase', marginBottom: 6,
                }}>{m.tag}</p>

                <p className="font-display" style={{ fontSize: 15.5, fontWeight: 700, color: 'var(--text)', marginBottom: 5 }}>{m.label}</p>
                <p style={{ fontSize: 12.5, color: 'var(--text2)', lineHeight: 1.55, marginBottom: 10 }}>{m.desc}</p>

                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginBottom: 12 }}>
                  {m.tech.map(t => (
                    <span key={t} style={{
                      padding: '3px 9px', borderRadius: 20,
                      fontSize: 10.5, fontFamily: 'JetBrains Mono,monospace',
                      background: `color-mix(in srgb, ${m.color} 8%, transparent)`,
                      border: `1px solid color-mix(in srgb, ${m.color} 18%, transparent)`,
                      color: m.color,
                    }}>{t}</span>
                  ))}
                </div>

                <div style={{ fontSize: 12, color: m.color, fontFamily: 'JetBrains Mono,monospace', fontWeight: 600 }}>
                  Open {m.label} →
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <style>{`
        .dash-module-card { transition: transform 0.28s cubic-bezier(0.16,1,0.3,1), border-color 0.28s, box-shadow 0.28s; }
        .dash-module-card:hover { transform: translateY(-4px); border-color: var(--border2); box-shadow: var(--shadow-sm); }
        .dash-module-card:hover .dash-module-img { transform: scale(1.06); }
        .dash-module-img { transition: transform 0.5s cubic-bezier(0.16,1,0.3,1); }
        .dash-sample-panel {
          display: flex; align-items: center; justify-content: space-between; gap: 1.25rem;
          flex-wrap: wrap; margin: 0 0 1.75rem; padding: 1.1rem 1.25rem;
          border: 1px solid var(--border); border-radius: 14px; background: var(--card);
        }
        .dash-sample-copy { display: flex; align-items: flex-start; gap: 0.85rem; flex: 1 1 28rem; min-width: 0; }
        .dash-sample-icon {
          display: grid; flex: 0 0 auto; place-items: center; width: 40px; height: 40px;
          border: 1px solid var(--border2); border-radius: 10px; background: var(--green-dim); color: var(--green);
        }
        .dash-sample-copy h2 { margin: 0 0 0.25rem; color: var(--text); font: 700 1rem 'Syne', sans-serif; }
        .dash-sample-copy p, .dash-sample-error {
          max-width: 74ch; color: var(--text2); font-size: 0.84rem; line-height: 1.55;
        }
        .dash-sample-error { flex-basis: 100%; margin: 0 0 0 3.25rem; color: var(--red); }
        .dash-sample-button {
          display: inline-flex; align-items: center; justify-content: center; gap: 0.45rem;
          min-height: 42px; padding: 0.6rem 0.85rem; border: 1px solid var(--border2);
          border-radius: 10px; background: var(--bg2); color: var(--text); font: inherit;
          font-size: 0.84rem; font-weight: 700; cursor: pointer;
        }
        .dash-sample-button:hover:not(:disabled) { background: var(--card-hover); }
        .dash-sample-button:disabled { cursor: wait; opacity: 0.7; }
        .dash-sample-button:focus-visible {
          outline: 3px solid var(--gold); outline-offset: 3px;
        }
        .dash-sample-spinner { animation: dash-spin 0.9s linear infinite; }
        @keyframes dash-spin { to { transform: rotate(360deg); } }
        @media (max-width: 520px) {
          .dash-sample-panel { align-items: flex-start; }
          .dash-sample-button { width: 100%; }
          .dash-sample-error { margin-left: 0; }
        }
        @media (prefers-reduced-motion: reduce) {
          .dash-sample-spinner { animation: none !important; }
        }
      `}</style>
    </div>
  )
}

/* ── styles ── */
const st = {
  wrap: { padding: '0 clamp(1rem,3vw,2.25rem) 2rem', maxWidth: 1440, margin: '0 auto' },

  hero: {
    position: 'relative',
    height: 'clamp(420px, 58vw, 560px)',
    width: '100%',
    overflow: 'hidden',
  },
  heroImg: { position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover' },
  heroOverlay: {
    position: 'absolute', inset: 0,
    background: 'linear-gradient(100deg, rgba(18,32,27,0.94) 0%, rgba(18,32,27,0.80) 32%, rgba(18,32,27,0.30) 62%, rgba(18,32,27,0.08) 100%)',
  },
  heroContent: {
    position: 'relative', zIndex: 1, height: '100%',
    display: 'flex', flexDirection: 'column', justifyContent: 'center',
    padding: '0 clamp(1.25rem,5vw,4rem)', maxWidth: 640,
  },
  badge: {
    display: 'inline-flex', alignItems: 'center', gap: 8, alignSelf: 'flex-start',
    padding: '6px 16px', borderRadius: 24,
    background: 'rgba(47,143,124,0.16)', border: '1px solid rgba(47,143,124,0.4)',
    fontFamily: "'JetBrains Mono', monospace", fontSize: 11, letterSpacing: '0.13em',
    color: '#7fd9c4', textTransform: 'uppercase', marginBottom: '1.25rem',
  },
  badgeDot: { width: 6, height: 6, borderRadius: '50%', background: '#2f8f7c' },
  title: {
    fontFamily: "'Syne', sans-serif", fontWeight: 800,
    fontSize: 'clamp(30px,5vw,52px)', lineHeight: 1.06, letterSpacing: '-0.025em',
    color: '#fdfbf5', marginBottom: '1.1rem', textShadow: '0 2px 20px rgba(0,0,0,0.35)',
  },
  subtitle: { fontSize: 'clamp(13.5px,1.6vw,15.5px)', color: 'rgba(253,251,245,0.82)', lineHeight: 1.65, maxWidth: 440, marginBottom: '1.75rem' },
  actions: { display: 'flex', flexWrap: 'wrap', gap: 12 },
  btnPrimary: {
    padding: '12px 22px', borderRadius: 12, border: 'none', cursor: 'pointer',
    background: 'linear-gradient(135deg, #2f8f7c, #d3a030)', color: '#12201b',
    fontWeight: 700, fontSize: 13.5,
  },
  btnSecondary: {
    padding: '12px 22px', borderRadius: 12, cursor: 'pointer',
    background: 'rgba(255,255,255,0.1)', border: '1.5px solid rgba(255,255,255,0.35)',
    backdropFilter: 'blur(6px)', color: '#fdfbf5', fontWeight: 600, fontSize: 13.5,
  },
}
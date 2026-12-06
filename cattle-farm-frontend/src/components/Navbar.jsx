import { useState, useEffect } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { HeartPulse, LayoutDashboard, Milk, Moon, Stethoscope, Sun, WalletCards } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import cattleLogo from "../assets/cattle.png"
const NAV_ITEMS = [
  { path: '/',        label: 'Dashboard', Icon: LayoutDashboard },
  { path: '/health',  label: 'Health', Icon: HeartPulse },
  { path: '/vet',     label: 'Vet care', Icon: Stethoscope },
  { path: '/milk',    label: 'Milk', Icon: Milk },
  { path: '/finance', label: 'Finance', Icon: WalletCards },
]

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [theme, setTheme]       = useState(() => localStorage.getItem('theme') || 'dark')
  const [signoutError, setSignoutError] = useState('')
  const location                = useLocation()
  const navigate                = useNavigate()
  const { user, signOut }        = useAuth()

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('theme', theme)
  }, [theme])

  useEffect(() => { setMenuOpen(false) }, [location])

  const toggleTheme = () => setTheme(t => t === 'dark' ? 'light' : 'dark')
  const isLight     = theme === 'light'
  const handleSignout = async () => {
    setSignoutError('')
    try {
      await signOut()
      navigate('/signin', { replace: true })
    } catch {
      setSignoutError('Could not sign out. Check your connection and try again.')
    }
  }

  return (
    <>
      {/* ── TOP NAV ── */}
      <nav className="topnav">
        {/* Brand */}
        <NavLink to="/" className="topnav-brand">
          <div className="floating-logo">
            <img
              src={cattleLogo}
              alt="GauRaksha Logo"
              className="logo-image"
            />
          </div>
        </NavLink>

        {/* Desktop links */}
        <div className="topnav-links">
          {NAV_ITEMS.map(({ path, label, Icon }) => (
            <NavLink
              key={path}
              to={path}
              end={path === '/'}
              className={({ isActive }) => `topnav-link${isActive ? ' active' : ''}`}
            >
              <Icon size={16} strokeWidth={1.8} aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </div>

        {/* Right actions */}
        <div className="topnav-actions">
          <NavLink
            to="/account"
            className="topnav-account"
            aria-label={`Manage ${user.farm_name} account`}
            title={user.farm_name}
          >
            Farm account
          </NavLink>
          <button className="btn-ghost topnav-signout" onClick={handleSignout}>Sign out</button>
          <button className="btn-theme" onClick={toggleTheme} aria-label="Toggle theme">
            {isLight
              ? <Moon size={16} aria-hidden="true" />
              : <Sun size={16} aria-hidden="true" />}
          </button>
        </div>

        {/* Mobile hamburger */}
        <button
          className={`hamburger${menuOpen ? ' open' : ''}`}
          onClick={() => setMenuOpen(o => !o)}
          aria-label="Menu"
        >
          <span /><span /><span />
        </button>
      </nav>

      {/* ── MOBILE MENU ── */}
      <div className={`mobile-menu${menuOpen ? ' open' : ''}`}>
        {NAV_ITEMS.map(({ path, label, Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === '/'}
            className={({ isActive }) => `mobile-menu-link${isActive ? ' active' : ''}`}
          >
            <Icon size={17} strokeWidth={1.8} aria-hidden="true" />
            {label}
          </NavLink>
        ))}
        <div className="mobile-menu-divider" />
        <NavLink to="/account" className="mobile-menu-link">
          Farm account · {user.farm_name}
        </NavLink>
        <button className="mobile-menu-link mobile-signout" onClick={handleSignout}>
          Sign out
        </button>
        {signoutError && <p className="nav-error" role="alert">{signoutError}</p>}
        <div className="mobile-theme-row">
          <span className="mobile-theme-label">
            {isLight
              ? <><Sun size={15} aria-hidden="true" /> Light mode</>
              : <><Moon size={15} aria-hidden="true" /> Dark mode</>}
          </span>
          <button className="btn-theme" onClick={toggleTheme} aria-label="Toggle theme">
            {isLight
              ? <Moon size={16} aria-hidden="true" />
              : <Sun size={16} aria-hidden="true" />}
          </button>
        </div>
      </div>
      {signoutError && <p className="nav-error nav-error-desktop" role="alert">{signoutError}</p>}
    </>
  )
}
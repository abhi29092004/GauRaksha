import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  Check,
  Copy,
  Clock3,
  LoaderCircle,
  MapPin,
  Navigation,
  Phone,
  RefreshCw,
  ShieldCheck,
  Stethoscope,
  Video,
} from 'lucide-react'
import { healthAPI, vetAPI } from '../services/api'
import { subscribeToVetUpdates } from '../services/socket'
import './vet.css'

const formatDate = (value) => {
  if (!value) return 'Date unavailable'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? 'Date unavailable'
    : new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

const getErrorMessage = (error, fallback) => {
  const detail = error.response?.data?.detail
  return typeof detail === 'string' ? detail : fallback
}

const mapSearchUrl = (location) => {
  const query = location
    ? `veterinary clinic near ${location.lat},${location.lng}`
    : 'veterinary clinic near me'
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`
}

const clinicMapUrl = (clinic) =>
  `https://www.google.com/maps/dir/?api=1&destination=${clinic.lat},${clinic.lng}`

const osmClinicUrl = (clinic) =>
  `https://www.openstreetmap.org/${clinic.osm_type}/${clinic.osm_id}`

export default function Vet() {
  const [tab, setTab] = useState('guidance')
  const [form, setForm] = useState({
    cattle_id: '',
    symptoms: '',
    duration: '',
  })
  const [cattle, setCattle] = useState([])
  const [cattleError, setCattleError] = useState('')
  const [result, setResult] = useState(null)
  const [formError, setFormError] = useState('')
  const [guidanceLoading, setGuidanceLoading] = useState(false)
  const [videoRoom, setVideoRoom] = useState(null)
  const [videoError, setVideoError] = useState('')
  const [videoLoading, setVideoLoading] = useState(false)
  const [videoCopied, setVideoCopied] = useState(false)

  const [location, setLocation] = useState(null)
  const [clinics, setClinics] = useState([])
  const [clinicError, setClinicError] = useState('')
  const [clinicLoading, setClinicLoading] = useState(false)

  const [consultations, setConsultations] = useState([])
  const [consultationError, setConsultationError] = useState('')
  const [consultationsLoading, setConsultationsLoading] = useState(true)
  const [realtimeConnected, setRealtimeConnected] = useState(false)
  const [lastUpdated, setLastUpdated] = useState(null)

  const loadConsultations = useCallback(async () => {
    try {
      const response = await vetAPI.getConsultations(20)
      setConsultations(response.data)
      setConsultationError('')
      setLastUpdated(new Date())
    } catch (error) {
      setConsultationError(getErrorMessage(error, 'Could not load recent cases. Check your connection and try again.'))
    } finally {
      setConsultationsLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    healthAPI.getCattle()
      .then((response) => {
        if (active) setCattle(response.data)
      })
      .catch(() => {
        if (active) setCattleError('Animal records could not be loaded. You can still ask for guidance without selecting an animal.')
      })
    return () => { active = false }
  }, [])

  useEffect(() => {
    loadConsultations()
    const unsubscribe = subscribeToVetUpdates(loadConsultations, setRealtimeConnected)
    const refreshTimer = window.setInterval(loadConsultations, 30000)

    return () => {
      window.clearInterval(refreshTimer)
      unsubscribe()
    }
  }, [loadConsultations])

  const submitSymptoms = async (event) => {
    event.preventDefault()
    const symptoms = form.symptoms.trim()
    if (symptoms.length < 5) {
      setFormError('Add a little more detail about what you are seeing (at least 5 characters).')
      return
    }

    setFormError('')
    setResult(null)
    setGuidanceLoading(true)
    const durationNote = form.duration ? `\n\nSymptoms started: ${form.duration}.` : ''

    try {
      const response = await vetAPI.firstAid({
        cattle_id: form.cattle_id ? Number(form.cattle_id) : null,
        symptoms: `${symptoms}${durationNote}`,
      })
      setResult(response.data)
      await loadConsultations()
    } catch (error) {
      setFormError(getErrorMessage(error, 'Could not save this case. Your notes are still here; check your connection and try again.'))
    } finally {
      setGuidanceLoading(false)
    }
  }

  const searchNearbyClinics = () => {
    setClinicError('')
    if (!navigator.geolocation) {
      setClinicError('Location sharing is not available in this browser. You can still search in Google Maps.')
      return
    }

    setClinicLoading(true)
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        const nextLocation = { lat: coords.latitude, lng: coords.longitude }
        setLocation(nextLocation)
        try {
          const response = await vetAPI.getNearbyVets(nextLocation.lat, nextLocation.lng)
          setClinics(response.data.vets)
        } catch (error) {
          setClinics([])
          setClinicError(getErrorMessage(error, 'Clinic listings are temporarily unavailable. Try the map search instead.'))
        } finally {
          setClinicLoading(false)
        }
      },
      (error) => {
        const message = error.code === error.PERMISSION_DENIED
          ? 'Location access was declined. Allow it in your browser settings, or search in Google Maps.'
          : error.code === error.TIMEOUT
            ? 'Your location took too long to load. Try again or search in Google Maps.'
            : 'Could not get your location. Check your device settings or search in Google Maps.'
        setClinicError(message)
        setClinicLoading(false)
      },
      { enableHighAccuracy: false, maximumAge: 60000, timeout: 12000 },
    )
  }

  const createVideoRoom = async () => {
    setVideoError('')
    setVideoCopied(false)
    setVideoLoading(true)
    try {
      const response = await vetAPI.createVideoRoom()
      setVideoRoom(response.data)
    } catch (error) {
      setVideoError(getErrorMessage(error, 'A video room could not be created. Check your connection and try again.'))
    } finally {
      setVideoLoading(false)
    }
  }

  const copyVideoLink = async () => {
    if (!videoRoom?.url) return
    try {
      await navigator.clipboard.writeText(videoRoom.url)
      setVideoCopied(true)
      setVideoError('')
    } catch {
      setVideoError('Clipboard access is unavailable. Open the room link and copy it from the browser address bar.')
    }
  }

  return (
    <div className="vet-page">
      <header className="vet-header">
        <div>
          <h1 className="font-display">Vet care</h1>
          <p>Get cautious first-aid guidance, find a nearby clinic, and keep track of each case.</p>
        </div>
        <span className={`vet-connection ${realtimeConnected ? 'is-connected' : ''}`} role="status">
          <span aria-hidden="true" />
          {realtimeConnected ? 'Live case updates on' : 'Checking for case updates'}
        </span>
      </header>

      <aside className="vet-safety" role="note">
        <AlertTriangle size={21} aria-hidden="true" />
        <p>
          <strong>Severe symptoms need a veterinarian.</strong> If the animal is struggling to breathe,
          has collapsed, is bleeding heavily, or is rapidly getting worse, contact a vet now.
          This page cannot diagnose or treat an animal.
        </p>
        <button type="button" className="vet-text-button" onClick={() => setTab('clinics')}>
          Find a clinic
        </button>
      </aside>

      <div className="vet-tabs" role="group" aria-label="Vet care options">
        <button
          type="button"
          id="vet-tab-guidance"
          aria-pressed={tab === 'guidance'}
          aria-controls="vet-panel-guidance"
          className={tab === 'guidance' ? 'is-active' : ''}
          onClick={() => setTab('guidance')}
        >
          <Stethoscope size={17} aria-hidden="true" />
          AI guidance
        </button>
        <button
          type="button"
          id="vet-tab-clinics"
          aria-pressed={tab === 'clinics'}
          aria-controls="vet-panel-clinics"
          className={tab === 'clinics' ? 'is-active' : ''}
          onClick={() => setTab('clinics')}
        >
          <MapPin size={17} aria-hidden="true" />
          Clinics
        </button>
        <button
          type="button"
          id="vet-tab-video"
          aria-pressed={tab === 'video'}
          aria-controls="vet-panel-video"
          className={tab === 'video' ? 'is-active' : ''}
          onClick={() => setTab('video')}
        >
          <Video size={17} aria-hidden="true" />
          Video room
        </button>
      </div>

      {tab === 'guidance' ? (
        <section
          id="vet-panel-guidance"
          aria-label="First-aid guidance form"
          className="vet-guidance-grid"
        >
          <form className="vet-panel vet-form" onSubmit={submitSymptoms}>
            <div className="vet-panel-heading">
              <div>
                <h2>Tell us what you have noticed</h2>
                <p>Clear details help the guidance service give a more useful response.</p>
              </div>
              <ShieldCheck size={21} aria-hidden="true" />
            </div>

            <div>
              <label htmlFor="vet-cattle">Animal <span>(optional)</span></label>
              <select
                id="vet-cattle"
                name="cattle_id"
                value={form.cattle_id}
                onChange={(event) => setForm({ ...form, cattle_id: event.target.value })}
              >
                <option value="">Do not link to an animal</option>
                {cattle.map((animal) => (
                  <option key={animal.id} value={animal.id}>
                    {animal.name ? `${animal.name} · ` : ''}{animal.tag_number}
                  </option>
                ))}
              </select>
              {cattleError && <p className="vet-field-note">{cattleError}</p>}
            </div>

            <div>
              <label htmlFor="vet-duration">When did this start? <span>(optional)</span></label>
              <select
                id="vet-duration"
                name="duration"
                value={form.duration}
                onChange={(event) => setForm({ ...form, duration: event.target.value })}
              >
                <option value="">Choose a time</option>
                <option value="within the last 6 hours">Within the last 6 hours</option>
                <option value="6 to 24 hours ago">6 to 24 hours ago</option>
                <option value="more than a day ago">More than a day ago</option>
                <option value="not sure">I am not sure</option>
              </select>
            </div>

            <div>
              <label htmlFor="vet-symptoms">What is happening? <span>(required)</span></label>
              <textarea
                id="vet-symptoms"
                name="symptoms"
                rows={5}
                maxLength={2000}
                required
                minLength={5}
                value={form.symptoms}
                onChange={(event) => setForm({ ...form, symptoms: event.target.value })}
                placeholder="For example: not eating since morning, breathing faster than usual, or a swollen leg."
                aria-describedby="vet-symptoms-help"
              />
              <p id="vet-symptoms-help" className="vet-field-note">
                Include changes in eating, movement, breathing, and temperature if known.
              </p>
            </div>

            {formError && <p className="vet-inline-error" role="alert">{formError}</p>}
            <button type="submit" className="vet-primary-button" disabled={guidanceLoading}>
              {guidanceLoading
                ? <><LoaderCircle size={17} className="vet-spinner" aria-hidden="true" /> Preparing guidance…</>
                : <><Stethoscope size={17} aria-hidden="true" /> Get first-aid guidance</>}
            </button>
            <p className="vet-privacy-note">
              Notes are saved with this case. They are sent to the server’s configured Ollama service (local by default); avoid personal information.
            </p>
          </form>

          <section className="vet-panel vet-result" aria-live="polite">
            {result ? (
              <>
                <div className="vet-panel-heading">
                  <div>
                    <p className="vet-result-label">
                      {result.guidance_source === 'offline' ? 'Guidance service unavailable' : 'AI first-aid guidance'}
                    </p>
                    <h2>{result.guidance_source === 'offline' ? 'Please contact a veterinarian' : 'What you can do next'}</h2>
                  </div>
                  <span className="vet-case-id">Case #{result.consultation_id}</span>
                </div>
                <div className="vet-guidance-copy">{result.ai_response}</div>
                {result.guidance_source !== 'offline' && (
                  <p className="vet-disclaimer">
                    AI responses can be wrong. This is general information, not a diagnosis or treatment plan; confirm next steps with a veterinarian.
                  </p>
                )}
                <button type="button" className="vet-secondary-button" onClick={() => setTab('clinics')}>
                  <MapPin size={17} aria-hidden="true" />
                  Find a nearby clinic
                </button>
              </>
            ) : (
              <div className="vet-empty-guidance">
                <span className="vet-empty-icon"><Stethoscope size={25} aria-hidden="true" /></span>
                <h2>Guidance will appear here</h2>
                <p>Describe the changes you have noticed. The result will be saved as a case for later reference.</p>
              </div>
            )}
          </section>
        </section>
      ) : tab === 'clinics' ? (
        <section
          id="vet-panel-clinics"
          aria-label="Nearby veterinary clinics"
          className="vet-clinics-panel"
        >
          <div className="vet-clinic-search">
            <div>
              <h2>Find veterinary clinics near you</h2>
              <p>Share your location to search real clinic listings from OpenStreetMap.</p>
            </div>
            <button type="button" className="vet-primary-button" onClick={searchNearbyClinics} disabled={clinicLoading}>
              {clinicLoading
                ? <><LoaderCircle size={17} className="vet-spinner" aria-hidden="true" /> Searching nearby…</>
                : <><Navigation size={17} aria-hidden="true" /> Use my location</>}
            </button>
          </div>

          <p className="vet-location-disclosure">
            Your location is requested only when you press the button. If allowed, approximate coordinates go to OpenStreetMap data services for the search. Google Maps receives them only if you choose to open its map link.
          </p>

          {clinicError && (
            <div className="vet-inline-error" role="alert">
              <span>{clinicError}</span>
              <a href={mapSearchUrl(location)} target="_blank" rel="noreferrer">
                Search Google Maps <ArrowUpRight size={15} aria-hidden="true" />
              </a>
            </div>
          )}

          {location && (
            <div className="vet-location-summary">
              <MapPin size={16} aria-hidden="true" />
              <span>Search centered on your current location</span>
              <a href={mapSearchUrl(location)} target="_blank" rel="noreferrer">
                Open Google Maps <ArrowUpRight size={15} aria-hidden="true" />
              </a>
            </div>
          )}

          {clinicLoading ? (
            <div className="vet-clinic-empty" role="status">
              <LoaderCircle size={22} className="vet-spinner" aria-hidden="true" />
              <p>Looking for nearby clinic listings…</p>
            </div>
          ) : clinics.length > 0 ? (
            <>
              <div className="vet-clinic-list" aria-label="Nearby veterinary clinics">
                {clinics.map((clinic) => (
                  <article className="vet-clinic-row" key={`${clinic.osm_type}-${clinic.osm_id}`}>
                    <div className="vet-clinic-icon"><Stethoscope size={19} aria-hidden="true" /></div>
                    <div className="vet-clinic-details">
                      <h3>{clinic.name}</h3>
                      <p>{clinic.distance_km} km away{clinic.address ? ` · ${clinic.address}` : ''}</p>
                      {clinic.opening_hours && <p className="vet-clinic-hours">Hours listed: {clinic.opening_hours}</p>}
                      {!clinic.phone && <p className="vet-clinic-hours">No phone number is listed for this clinic.</p>}
                    </div>
                    <div className="vet-clinic-actions">
                      {clinic.phone && (
                        <a className="vet-secondary-button" href={`tel:${clinic.phone.replace(/[^\d+]/g, '')}`}>
                          <Phone size={16} aria-hidden="true" /> Call
                        </a>
                      )}
                      <a className="vet-map-link" href={clinicMapUrl(clinic)} target="_blank" rel="noreferrer">
                        Directions <ArrowUpRight size={15} aria-hidden="true" />
                      </a>
                      <a className="vet-source-link" href={osmClinicUrl(clinic)} target="_blank" rel="noreferrer">
                        Listing details
                      </a>
                    </div>
                  </article>
                ))}
              </div>
              <p className="vet-attribution">Map data © OpenStreetMap contributors. Listings may be incomplete or out of date; call ahead to confirm.</p>
            </>
          ) : (
            !clinicError && (
              <div className="vet-clinic-empty">
                <MapPin size={22} aria-hidden="true" />
                <h3>{location ? 'No listings found nearby' : 'Location has not been shared'}</h3>
                <p>
                  {location
                    ? 'Try Google Maps to look for clinics that are not listed in OpenStreetMap.'
                    : 'Allow location access to search nearby, or search Google Maps without sharing it here.'}
                </p>
                <a className="vet-map-link" href={mapSearchUrl(location)} target="_blank" rel="noreferrer">
                  Search Google Maps <ArrowUpRight size={15} aria-hidden="true" />
                </a>
              </div>
            )
          )}
        </section>
      ) : (
        <section id="vet-panel-video" aria-label="Video room with a veterinarian" className="vet-video-panel">
          <div className="vet-video-grid">
            <div>
              <h2>Meet a veterinarian online</h2>
              <p>
                Call a clinic from Nearby clinics first, then create a room and share its link with the veterinarian.
                GauRaksha does not contact or invite a clinic automatically.
              </p>
              <p className="vet-video-warning">
                Jitsi rooms are public and protected only by an unpredictable link. Anyone with the link may join;
                do not post it publicly or share sensitive details.
              </p>
              <div className="vet-video-actions">
                <button type="button" className="vet-primary-button" onClick={createVideoRoom} disabled={videoLoading}>
                  {videoLoading
                    ? <><LoaderCircle size={17} className="vet-spinner" aria-hidden="true" /> Creating room…</>
                    : <><Video size={17} aria-hidden="true" /> {videoRoom ? 'Create a new room' : 'Create video room'}</>}
                </button>
                <button type="button" className="vet-secondary-button" onClick={() => setTab('clinics')}>
                  <Phone size={16} aria-hidden="true" /> Find a clinic
                </button>
              </div>
            </div>
            <div className="vet-video-result" aria-live="polite">
              {videoError && <p className="vet-inline-error" role="alert">{videoError}</p>}
              {videoRoom ? (
                <>
                  <p className="vet-video-ready"><Check size={17} aria-hidden="true" /> Room link ready to share</p>
                  <a className="vet-primary-button" href={videoRoom.url} target="_blank" rel="noopener noreferrer">
                    <Video size={17} aria-hidden="true" /> Open video room
                    <ArrowUpRight size={15} aria-hidden="true" />
                  </a>
                  <button type="button" className="vet-secondary-button" onClick={copyVideoLink}>
                    <Copy size={16} aria-hidden="true" /> Copy room link
                  </button>
                  {videoCopied && <p className="vet-video-ready" role="status"><Check size={15} aria-hidden="true" /> Link copied</p>}
                  <p className="vet-video-link">{videoRoom.url}</p>
                  <p className="vet-video-note">{videoRoom.note}</p>
                </>
              ) : (
                <p className="vet-video-note">Create a room when you are ready to share a call link with a veterinarian.</p>
              )}
            </div>
          </div>
        </section>
      )}

      <section className="vet-history" aria-labelledby="vet-history-title">
        <div className="vet-history-heading">
          <div>
            <h2 id="vet-history-title">Recent cases</h2>
            <p>
              {lastUpdated
                ? `Updated ${formatDate(lastUpdated)}`
                : 'Cases are saved to this farm’s records.'}
            </p>
          </div>
          <button type="button" className="vet-refresh-button" onClick={loadConsultations} disabled={consultationsLoading}>
            <RefreshCw size={16} aria-hidden="true" className={consultationsLoading ? 'vet-spinner' : ''} />
            Refresh
          </button>
        </div>

        {consultationError && (
          <div className="vet-inline-error" role="alert">
            <span>{consultationError}</span>
            <button type="button" className="vet-text-button" onClick={loadConsultations}>Try again</button>
          </div>
        )}

        {consultationsLoading ? (
          <p className="vet-history-empty" role="status">Loading recent cases…</p>
        ) : consultations.length === 0 ? (
          !consultationError && <p className="vet-history-empty">No cases yet. First-aid requests will appear here.</p>
        ) : (
          <div className="vet-history-list">
            {consultations.map((consultation) => (
              <details className="vet-history-item" key={consultation.id}>
                <summary>
                  <span className="vet-history-status">{consultation.status || 'open'}</span>
                  <span className="vet-history-summary">
                    <strong>{consultation.cattle_id ? `Animal #${consultation.cattle_id}` : 'Unlinked animal'}</strong>
                    <span>{consultation.symptoms}</span>
                  </span>
                  <span className="vet-history-date"><Clock3 size={14} aria-hidden="true" />{formatDate(consultation.created_at)}</span>
                </summary>
                {consultation.ai_response && (
                  <div className="vet-history-response">
                    <h3>Guidance saved with this case</h3>
                    <p>{consultation.ai_response}</p>
                  </div>
                )}
              </details>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

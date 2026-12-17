import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

async function api(path, options = {}) {
  const res = await fetch('/api' + path, {
    ...options,
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + (localStorage.token || '') },
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Please check your details')
  return data
}

function Auth({ done, fail }) {
  const [signup, setSignup] = useState(true)
  const [f, setF] = useState({ name: '', email: '', password: '' })
  const set = k => e => setF({ ...f, [k]: e.target.value })
  async function submit(e) {
    e.preventDefault()
    try {
      const d = await api(signup ? '/signup' : '/login', { method: 'POST', body: JSON.stringify(f) })
      localStorage.token = d.token; localStorage.name = d.name; done()
    } catch (err) { fail(err.message) }
  }
  return <form className="card form" onSubmit={submit}>
    <h2>{signup ? 'Create account' : 'Log in'}</h2>
    {signup && <input id="name" placeholder="Name" required value={f.name} onChange={set('name')} />}
    <input id="email" type="email" placeholder="Email" required value={f.email} onChange={set('email')} />
    <input id="password" type="password" placeholder="Password (min 6 characters)" minLength="6" required value={f.password} onChange={set('password')} />
    <div className="row">
      <button id="submit">{signup ? 'Sign up' : 'Log in'}</button>
      <button type="button" onClick={() => setSignup(!signup)}>{signup ? 'I have an account' : 'I am new'}</button>
    </div>
  </form>
}

function App() {
  const [page, setPage] = useState(localStorage.token ? 'movies' : 'auth')
  const [movies, setMovies] = useState([])
  const [shows, setShows] = useState([])
  const [show, setShow] = useState(null)
  const [picked, setPicked] = useState([])
  const [bookings, setBookings] = useState([])
  const [msg, setMsg] = useState('')
  useEffect(() => { api('/movies').then(setMovies).catch(e => setMsg(e.message)) }, [])
  const run = fn => async () => { setMsg(''); try { await fn() } catch (e) { setMsg(e.message) } }
  const openMovie = id => run(async () => { setShows(await api(`/movies/${id}/shows`)); setPage('shows') })
  const openShow = id => run(async () => { setShow(await api('/shows/' + id)); setPicked([]); setPage('seats') })
  const openBookings = run(async () => { setBookings(await api('/bookings')); setPage('bookings') })
  const book = run(async () => {
    await api('/bookings', { method: 'POST', body: JSON.stringify({ showId: show.id, seats: picked }) })
    setBookings(await api('/bookings')); setPage('bookings'); setMsg('Booking confirmed!')
  })
  const cancel = id => run(async () => {
    await api('/bookings/' + id, { method: 'DELETE' })
    setBookings(await api('/bookings')); setMsg('Booking cancelled')
  })
  const toggle = s => setPicked(picked.includes(s) ? picked.filter(x => x !== s) : [...picked, s])
  const logout = () => { localStorage.clear(); setPage('auth'); setMsg('') }

  return <>
    <nav><b>🎬 CineBook</b>{page !== 'auth' && <>
      <button onClick={() => { setMsg(''); setPage('movies') }}>Movies</button>
      <button id="my-bookings" onClick={openBookings}>My bookings</button>
      <button onClick={logout}>Log out</button></>}</nav>
    <main>
      {msg && <p className="msg" id="message">{msg}</p>}
      {page === 'auth' && <Auth fail={setMsg} done={() => { setMsg(''); setPage('movies') }} />}
      {page === 'movies' && <><h2>Now showing</h2>{movies.map(m => <div className="card" key={m.id}>
        <h3>{m.title}</h3><p>{m.language} · {m.genre} · {m.duration} min</p>
        <button id={'movie-' + m.id} onClick={openMovie(m.id)}>View shows</button></div>)}</>}
      {page === 'shows' && <><h2>Pick a show</h2>{shows.map(s => <div className="card" key={s.id}>
        <p>{s.theatre} · {s.showTime} · ₹{s.price}</p>
        <button id={'show-' + s.id} onClick={openShow(s.id)}>Select seats</button></div>)}</>}
      {page === 'seats' && <><h2>{show.theatre} · {show.showTime}</h2><div className="screen">SCREEN</div>
        <div className="seats">{show.seats.map(s => <button key={s} disabled={show.booked.includes(s)}
          className={'seat' + (picked.includes(s) ? ' on' : '')} onClick={() => toggle(s)}>{s}</button>)}</div>
        <button id="book" disabled={!picked.length} onClick={book}>Book {picked.length} seat(s) · ₹{picked.length * show.price}</button></>}
      {page === 'bookings' && <><h2>My bookings</h2>{!bookings.length && <p>No bookings yet.</p>}
        {bookings.map(b => <div className="card" key={b._id}>
          <p>Seats {b.seats.join(', ')} · ₹{b.amount} · {b.status}</p>
          {b.status === 'confirmed' && <button onClick={cancel(b._id)}>Cancel</button>}</div>)}</>}
    </main>
  </>
}

createRoot(document.getElementById('root')).render(<App />)

'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { label, languages } from './locale';

const Session = createContext(null);
const farmerLinks = [['/', 'dashboard'], ['/assistant', 'assistant'], ['/crop-photo', 'photo'],
  ['/market', 'market'], ['/weather', 'weather'], ['/schemes', 'schemes'], ['/support', 'support']];

export function useSession() { return useContext(Session); }

export function detail(error) {
  return typeof error?.detail === 'string' ? error.detail
    : error?.detail?.message || 'The request could not be completed.';
}

export function SessionProvider({ children }) {
  const [credential, setCredential] = useState(null);
  const [language, setLanguage] = useState('en');
  const [turns, setTurns] = useState([]);
  const [notice, setNotice] = useState('');
  const active = useRef(null);
  const turnNumber = useRef(0);
  const sessionToken = credential?.token;
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => { document.documentElement.lang = language; }, [language]);

  const logout = useCallback((expired = false) => {
    active.current = null;
    setCredential(null);
    setTurns([]);
    setNotice(expired ? 'Your session expired. Sign in again.' : '');
  }, []);

  const api = useCallback(async (path, options = {}) => {
    if (!sessionToken) throw new Error('Sign in to continue.');
    const response = await fetch(path, {
      ...options, cache: 'no-store',
      headers: { ...options.headers, Authorization: 'Bearer ' + sessionToken },
    });
    if (active.current !== credential) throw new Error('Session changed.');
    if (response.status === 401) logout(true);
    const payload = await response.json().catch(() => null);
    if (!response.ok) throw new Error(detail(payload));
    return payload;
  }, [credential, sessionToken, logout]);

  function uploadPhoto(file, onProgress) {
    if (!sessionToken) return Promise.reject(new Error('Sign in to continue.'));
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', '/api/images');
      xhr.setRequestHeader('Authorization', 'Bearer ' + sessionToken);
      xhr.responseType = 'json';
      xhr.timeout = 60000;
      xhr.upload.onprogress = e => { if (e.lengthComputable) onProgress(Math.round(e.loaded * 100 / e.total)); };
      xhr.onload = () => {
        if (active.current !== credential) { reject(new Error('Session changed.')); return; }
        if (xhr.status === 401) logout(true);
        if (xhr.status === 201) resolve(xhr.response);
        else reject(new Error(detail(xhr.response)));
      };
      xhr.onerror = xhr.ontimeout = () => reject(new Error('Upload interrupted. Try again.'));
      const data = new FormData();
      data.append('file', file);
      xhr.send(data);
    });
  }

  async function login(token) {
    const response = await fetch('/api/session', { headers: { Authorization: 'Bearer ' + token }, cache: 'no-store' });
    const profile = await response.json().catch(() => null);
    if (!response.ok) throw new Error(detail(profile));
    if (!['farmer', 'expert', 'field_officer', 'admin'].includes(profile?.role)) throw new Error('Unsupported profile.');
    setTurns([]);
    const next = { token, profile };
    active.current = next;
    setCredential(next);
    setNotice('');
    setLanguage(profile.language === 'hi-en' ? 'hi' : languages[profile.language] ? profile.language : 'en');
    router.replace(profile.role === 'farmer' ? '/' : '/support');
  }

  const profile = credential?.profile;
  function addTurn(turn) {
    if (active.current !== credential) return;
    const id = ++turnNumber.current;
    setTurns(previous => active.current === credential ? [...previous.slice(-19), { ...turn, id }] : previous);
  }
  const context = { profile, api, language, setLanguage, turns, addTurn, uploadPhoto, t: key => label(language, key) };
  if (!profile) return <Session.Provider value={context}>
    <SignIn login={login} notice={notice} />
  </Session.Provider>;

  const links = profile.role === 'farmer' ? farmerLinks : [['/support', 'support']];
  return <Session.Provider value={context}>
    <div className="app-frame" key={profile.subject}>
      <a className="skip" href="#content" lang="en">Skip to content</a>
      <aside className="rail">
        <Link className="brand" href={profile.role === 'farmer' ? '/' : '/support'}>
          <span className="brand-mark" aria-hidden="true">K</span><span>KisanVaani</span>
        </Link>
        <nav aria-label="Main navigation">
          {links.map(([href, key]) => <Link key={href} href={href}
            aria-current={pathname === href ? 'page' : undefined}>{context.t(key)}</Link>)}
        </nav>
      </aside>
      <div className="app-body">
        <header className="topbar">
          <div className="topbar-name"><strong>{profile.name}</strong>{profile.district && <span>{profile.district}</span>}</div>
          <div className="topbar-controls">
            <LanguageSelect />
            <Link href="/profile">{context.t('profile')}</Link>
            <button className="subtle" onClick={() => logout()}>{context.t('logout')}</button>
          </div>
        </header>
        <main id="content" className="workspace">{children}</main>
      </div>
    </div>
  </Session.Provider>;
}

function SignIn({ login, notice }) {
  const { t } = useSession();
  const [token, setToken] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try { await login(token.trim()); }
    catch (exc) { setError(exc.message); }
    finally { setBusy(false); }
  }
  return <main className="signin">
    <div className="signin-card">
      <div className="brand"><span className="brand-mark" aria-hidden="true">K</span>KisanVaani</div>
      <h1>{t('signin')}</h1>
      <p lang="en">Use the session token issued for your cooperative account.</p>
      {notice && <p role="status" lang="en">{notice}</p>}
      {error && <p className="warning" role="alert" lang="en">{error}</p>}
      <form onSubmit={submit}>
        <label htmlFor="session-token">{t('token')}</label>
        <input id="session-token" required type="password" autoComplete="off" value={token} onChange={e => setToken(e.target.value)} />
        <button disabled={busy || !token.trim()}>{busy ? t('loading') : t('signin')}</button>
      </form>
    </div>
  </main>;
}

export function LanguageSelect() {
  const { language, setLanguage, t } = useSession();
  return <label className="language">
    <span className="sr-only">{t('language')}</span>
    <select value={language} onChange={e => setLanguage(e.target.value)} aria-label={t('language')}>
      {Object.entries(languages).map(([key, name]) => <option value={key} key={key}>{name}</option>)}
    </select>
  </label>;
}

export function FarmerOnly({ children }) {
  const { profile } = useSession();
  return profile?.role === 'farmer' ? children : <section className="panel" lang="en">
    <h1>Farmer access required</h1><Link href="/support">Open expert support</Link>
  </section>;
}

export function useRemote(path) {
  const { api } = useSession();
  const [state, setState] = useState({ data: null, error: '', busy: !!path });
  const [version, setVersion] = useState(0);
  useEffect(() => {
    if (!path) { setState({ data: null, error: '', busy: false }); return; }
    const controller = new AbortController();
    setState({ data: null, error: '', busy: true });
    api(path, { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setState({ data, error: '', busy: false });
    }).catch(error => {
      if (!controller.signal.aborted) setState({ data: null, error: error.message, busy: false });
    });
    return () => controller.abort();
  }, [api, path, version]);
  return { ...state, refresh: () => setVersion(value => value + 1) };
}

export function RemoteState({ state }) {
  const { t } = useSession();
  if (state.busy) return <p role="status">{t('loading')}</p>;
  if (state.error) return <div><p role="alert" className="warning" lang="en">{state.error}</p>
    <button className="subtle" onClick={state.refresh}>{t('retry')}</button></div>;
  return null;
}

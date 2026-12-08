'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState, type FormEvent, type ReactNode } from 'react';
import { ArrowRight, Bell, ChevronDown, CircleHelp, Globe2, LayoutDashboard, Leaf, MapPin, MessageCircle, Package, ScrollText, Sprout, Sun, TrendingUp, UserCircle } from 'lucide-react';
import { errorMessage } from '../lib/api';
import { languages } from '../lib/locale';
import type { Language } from '../lib/types';
import { useSession } from './session';

export const farmerLinks = [
  { href: '/', label: 'dashboard', Icon: LayoutDashboard },
  { href: '/assistant', label: 'assistant', Icon: MessageCircle },
  { href: '/crop-photo', label: 'photo', Icon: Leaf },
  { href: '/market', label: 'market', Icon: TrendingUp },
  { href: '/weather', label: 'weather', Icon: Sun },
  { href: '/schemes', label: 'schemes', Icon: ScrollText },
  { href: '/support', label: 'support', Icon: CircleHelp },
] as const;

function Brand() {
  return <><span className="brand-mark"><Sprout size={23} aria-hidden /></span><span>KisanVaani</span></>;
}

export function AppShell({ children, logout, signingOut, sessionError, notice }: { children: ReactNode; logout: () => void; signingOut: boolean; sessionError: string; notice: string }) {
  const pathname = usePathname();
  const { profile, guest, t } = useSession();
  const farmer = guest || profile?.role === 'farmer';
  const assistantPage = pathname === '/assistant';
  const links = farmer ? farmerLinks : farmerLinks.slice(-1);
  return <div className={assistantPage ? 'app-frame' : 'app-frame product-shell'}>
    <a className="skip" href="#content" lang="en">Skip to content</a>
    <aside className="rail">
      <Link className="brand" href={farmer ? '/' : '/support'}><Brand /></Link>
      <nav aria-label="Main navigation">
        {links.map(({ href, label, Icon }) => <Link key={href} href={href}
          aria-current={pathname === href ? 'page' : undefined}><Icon size={19} aria-hidden />{t(label)}</Link>)}
        {farmer && !assistantPage && <Link href="/orders" aria-current={pathname === '/orders' ? 'page' : undefined}>
          <Package size={19} aria-hidden />{t('orders')}
        </Link>}
      </nav>
      <div className="rail-account"><UserCircle size={20} aria-hidden /><span>{guest ? 'Guest' : profile?.role.replaceAll('_', ' ')}</span></div>
    </aside>
    <div className="app-body">
      <header className="topbar">
        <div className="topbar-name"><strong>{guest ? 'Farmer workspace' : profile?.name}</strong>
          {!guest && profile?.district && <span><MapPin size={13} aria-hidden /> {profile.district}</span>}
        </div>
        <div className="topbar-controls">
          <LanguageSelect />
          {farmer && <Link className="icon-button" href="/#alerts" aria-label="Advisories"><Bell size={19} aria-hidden /></Link>}
          <details className="profile-menu" key={pathname} onKeyDown={event => {
            if (event.key !== 'Escape') return;
            event.currentTarget.open = false;
            event.currentTarget.querySelector('summary')?.focus();
          }}>
            <summary className="profile-link">
              <span className="avatar" aria-hidden>{guest ? 'G' : profile?.name.trim().slice(0, 1).toLocaleUpperCase()}</span>
              {t('profile')} <ChevronDown size={14} aria-hidden />
            </summary>
            <div className="profile-options">
              <Link href="/profile" aria-current={pathname === '/profile' ? 'page' : undefined}
                onClick={event => { const menu = event.currentTarget.closest('details'); if (menu) menu.open = false; }}>{t(profile ? 'profile' : 'signin')}</Link>
              {profile && <button className="subtle logout" onClick={logout} disabled={signingOut}>{t('logout')}</button>}
            </div>
          </details>
        </div>
      </header>
      <main id="content" className="workspace" tabIndex={-1}>{notice && <p className="warning" role="status">{notice}</p>}{sessionError && <p className="warning" role="alert">{sessionError}</p>}{children}</main>
    </div>
  </div>;
}

export function LanguageSelect({ accessibleLabel }: { accessibleLabel?: string } = {}) {
  const { language, setLanguage, answerLanguage, setAnswerLanguage, t } = useSession();
  return <label className="language">
    <Globe2 size={17} aria-hidden />
    <select value={accessibleLabel ? answerLanguage ?? '' : language}
      onChange={e => e.target.value ? setLanguage(e.target.value as Language) : setAnswerLanguage(undefined)}
      aria-label={accessibleLabel ?? t('language')}>
      {accessibleLabel && <option value="">Auto</option>}
      {Object.entries(languages).map(([key, name]) => <option value={key} key={key}>{name}</option>)}
    </select>
    <ChevronDown size={14} aria-hidden />
  </label>;
}

export function SignIn({ login, notice, checking, checkError, retry }: {
  login: (token: string) => Promise<void>;
  notice: string;
  checking: boolean;
  checkError: string;
  retry: () => void;
}) {
  const [token, setToken] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try { await login(token.trim()); }
    catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }

  return <main className="signin product-signin">
    <div className="signin-landscape">
      <div className="brand"><Brand /></div>
      <p>Your cooperative workspace</p>
    </div>
    <div className="signin-form">
      <div className="signin-card">
        <h1>{checking ? 'Checking session…' : 'Sign in'}</h1>
        {checking ? <p role="status">Checking for an existing cooperative session.</p> : <>
        <p className="muted">Use the session token issued for your cooperative account.</p>
        {checkError && <div><p role="alert" className="warning">{checkError}</p>
          <button type="button" className="subtle" onClick={retry}>Retry session check</button></div>}
        {notice && <p role="status">{notice}</p>}
        {error && <p className="warning" role="alert">{error}</p>}
        <form onSubmit={submit}>
          <label htmlFor="session-token">Session token</label>
          <input id="session-token" required type="password" autoComplete="off" value={token} onChange={e => setToken(e.target.value)} />
          <button disabled={busy || !token.trim()}>{busy ? 'Signing in…' : 'Sign in'} <ArrowRight size={17} aria-hidden /></button>
        </form></>}
        <Link className="signin-back" href="/">Back to farmer dashboard</Link>
      </div>
    </div>
  </main>;
}


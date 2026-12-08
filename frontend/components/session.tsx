'use client';

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { ApiError, createApi, endSession, restoreSession, startSession, type Api } from '../lib/api';
import { label } from '../lib/locale';
import type { Language, Profile, Turn } from '../lib/types';
import { AppShell, SignIn } from './shell';
import type { ReactNode } from 'react';

interface SessionValue {
  profile: Profile | null;
  guest: boolean;
  api: Api;
  language: Language;
  answerLanguage?: Language;
  setAnswerLanguage: (language?: Language) => void;
  setLanguage: (language: Language) => void;
  turns: Turn[];
  addTurn: (turn: Omit<Turn, 'id' | 'createdAt'>) => void;
  t: (key: string) => string;
}

const Session = createContext<SessionValue | null>(null);
export function useSession() {
  const value = useContext(Session);
  if (!value) throw new Error('The workspace requires an active session.');
  return value;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [checking, setChecking] = useState(true);
  const [checkError, setCheckError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [signingOut, setSigningOut] = useState(false);
  const [sessionError, setSessionError] = useState('');
  const [language, setDisplayLanguage] = useState<Language>('en');
  const [answerLanguage, setAnswerLanguage] = useState<Language>();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [notice, setNotice] = useState('');
  const active = useRef<Profile | null>(null);
  const startupRequest = useRef<Promise<Profile> | null>(null);
  const turnNumber = useRef(0);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => { document.documentElement.lang = language; }, [language]);

  const applyProfile = useCallback((next: Profile) => {
    if (!['farmer', 'expert', 'field_officer', 'admin'].includes(next?.role)) throw new Error('Unsupported profile.');
    active.current = next;
    setProfile(next);
    setTurns([]);
    setNotice('');
    setCheckError('');
    setDisplayLanguage(next.language === 'hi-en' ? 'hi' : next.language || 'en');
  }, []);

  useEffect(() => {
    let current = true;
    // Reuse the request during React's development effect replay.
    startupRequest.current ??= restoreSession();
    startupRequest.current.then(next => {
      if (current) applyProfile(next);
    }).catch(error => {
      if (!current) return;
      if (error instanceof ApiError && error.status === 401) {
        if (error.code) setNotice(error.message);
      } else if (error instanceof ApiError && error.status === 403) {
        setNotice(error.message);
      } else {
        setCheckError('We could not check your cooperative session. Try again.');
      }
    }).finally(() => { if (current) setChecking(false); });
    return () => { current = false; };
  }, [applyProfile, attempt]);

  const protectedPage = pathname === '/support' || pathname === '/profile' || pathname === '/orders';
  const guest = !profile || (!protectedPage && profile.role !== 'farmer');

  const clearSession = useCallback((expired: boolean) => {
    active.current = null;
    setProfile(null);
    setTurns([]);
    setSessionError('');
    setNotice(expired ? 'Your session expired. Sign in again.' : '');
  }, []);

  const api = useMemo(() => createApi(() => active.current === profile,
    () => { if (!guest) clearSession(true); }, guest), [profile, guest, clearSession]);

  async function login(token: string) {
    const next = await startSession(token);
    applyProfile(next);
    router.replace(next.role === 'farmer' ? (pathname === '/orders' ? '/orders' : '/') : '/support');
  }

  async function logout() {
    setSigningOut(true);
    setSessionError('');
    try {
      await endSession();
      clearSession(false);
    } catch {
      if (active.current) setSessionError('Sign-out failed. Try again.');
    } finally {
      setSigningOut(false);
    }
  }

  function retry() {
    startupRequest.current = null;
    setCheckError('');
    setNotice('');
    setChecking(true);
    setAttempt(value => value + 1);
  }

  function addTurn(turn: Omit<Turn, 'id' | 'createdAt'>) {
    if (active.current !== profile) return;
    const id = ++turnNumber.current;
    const createdAt = Date.now();
    setTurns(previous => active.current === profile ? [...previous.slice(-19), { ...turn, id, createdAt }] : previous);
  }

  if (!profile && protectedPage) return <SignIn login={login} notice={notice}
    checking={checking} checkError={checkError} retry={retry} />;
  const context = { profile, guest, api, language, answerLanguage, setAnswerLanguage,
    setLanguage: (value: Language) => { setDisplayLanguage(value); setAnswerLanguage(value); },
    turns, addTurn, t: (key: string) => label(language, key) };
  return <Session.Provider value={context}>
    <AppShell key={profile?.subject ?? 'guest'} logout={logout} signingOut={signingOut} sessionError={sessionError} notice={guest ? notice : ''}>{children}</AppShell>
  </Session.Provider>;
}


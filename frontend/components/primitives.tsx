'use client';

import { LoaderCircle } from 'lucide-react';
import type { Remote, TicketStatus } from '../lib/types';
import { useSession } from './session';

export function PageHeading({ title, description }: { title: string; description?: string }) {
  return <header className="page-heading"><h1>{title}</h1>{description && <p className="muted" lang="en">{description}</p>}</header>;
}

export function RemoteState({ state }: { state: Remote<unknown> }) {
  const { t } = useSession();
  if (state.busy) return <p className="loading muted" role="status"><LoaderCircle size={17} aria-hidden />{t('loading')}</p>;
  if (state.error) return <div><p role="alert" className="warning" lang="en">{state.error}</p>
    <button className="subtle" onClick={state.refresh}>{t('retry')}</button></div>;
  return null;
}

export function StatusBadge({ status }: { status: TicketStatus }) {
  const { t } = useSession();
  return <span className="badge" data-status={status}>{t(status)}</span>;
}


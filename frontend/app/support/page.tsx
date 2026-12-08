'use client';

import { Suspense, useRef, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { useSession } from '../../components/session';
import { PageHeading, RemoteState, StatusBadge } from '../../components/primitives';
import { Sources } from '../../components/evidence';
import { errorMessage, type Api } from '../../lib/api';
import { useRemote } from '../../lib/use-remote';
import type { Ticket, TicketUpdate } from '../../lib/types';
import { ClipboardList, Clock3, Inbox, ListChecks } from 'lucide-react';
import { displayDate } from '../../lib/locale';
import { EmptyState, PanelHeading } from '../../components/workspace-ui';

const loadTickets = (api: Api) => api.tickets();
const loadTicket = (api: Api, id: string) => api.ticket(id);
const groups = ['all', 'pending', 'active', 'resolved'] as const;
type Filter = typeof groups[number];
const filterLabels = { all: 'All cases', pending: 'Pending', active: 'In progress', resolved: 'Resolved' };

export default function SupportPage() { return <Suspense><Support /></Suspense>; }

function Support() {
  const params = useSearchParams();
  const [selected, setSelected] = useState(params.get('ticket_id') || '');
  const { t, language, api, profile } = useSession();
  const [filter, setFilter] = useState<Filter>('all');
  const [feedback, setFeedback] = useState('');
  const tickets = useRemote(api, loadTickets, 'queue');
  const ticket = useRemote(api, loadTicket, selected);
  const staff = !!profile && profile?.role !== 'farmer';
  const cases = tickets.data ?? [];
  const pending = cases.filter(item => item.status === 'PENDING');
  const active = cases.filter(item => item.status === 'ASSIGNED' || item.status === 'IN_REVIEW');
  const resolved = cases.filter(item => item.status === 'ANSWERED' || item.status === 'CLOSED');
  const shown = { all: cases, pending, active, resolved }[filter];

  return <div className="stack product-page">
    <PageHeading title={t('support')} description={staff ? 'Review and manage the cases available to your account.' : 'Track your requests and read responses from cooperative experts.'} />
    {staff && tickets.data && <div className="cards" lang="en">
      <div className="panel queue-stat"><Inbox size={21} aria-hidden /><span>Pending</span><strong>{pending.length}</strong></div>
      <div className="panel queue-stat"><Clock3 size={21} aria-hidden /><span>In progress</span><strong>{active.length}</strong></div>
      <div className="panel queue-stat"><ListChecks size={21} aria-hidden /><span>Resolved</span><strong>{resolved.length}</strong></div>
    </div>}
    {feedback && <p className="confirmation" role="status" lang="en">{feedback}</p>}
    <div className="ticket-layout">
      <section className="panel case-queue">
        <PanelHeading icon={ClipboardList} title={staff ? 'Case queue' : 'Your requests'}
          action={!!cases.length && <button className="subtle" onClick={tickets.refresh} lang="en">Refresh tickets</button>} />
        <RemoteState state={tickets} />
        {staff && !!cases.length && <div className="actions case-filters" lang="en">
          {groups.map(group => <button key={group} className="subtle" aria-pressed={filter === group} onClick={() => setFilter(group)}>{filterLabels[group]}</button>)}
        </div>}
        {shown.length ? <ul className="plain-list">{shown.map(item => <li key={item.ticket_id}>
          <button className="subtle ticket-choice" aria-pressed={item.ticket_id === selected}
            onClick={() => { setSelected(item.ticket_id); setFeedback(''); }}>
            <span>{item.question}</span><StatusBadge status={item.status} />
          </button>
          <div className="case-meta"><small>{displayDate(item.created_at, language)}</small>
            {staff && item.priority === 'HIGH' && <span className="badge priority" lang="en">High priority</span>}</div>
        </li>)}</ul> : tickets.data && <EmptyState icon={Inbox} title={filter === 'all' ? 'No requests yet' : 'No requests in this status'} />}
      </section>
      <section className="panel"><RemoteState state={ticket} />
        {ticket.data ? <TicketDetails key={ticket.data.ticket_id} item={ticket.data} refresh={message => {
          setFeedback(message); ticket.refresh(); tickets.refresh();
        }} /> : !selected && <EmptyState icon={ClipboardList} title="Select a request">Open a request to see its status, timeline and expert response.</EmptyState>}
      </section>
    </div>
  </div>;
}

function TicketDetails({ item, refresh }: { item: Ticket; refresh: (message: string) => void }) {
  const { api, profile, t, language } = useSession();
  const [response, setResponse] = useState('');
  const [staffId, setStaffId] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const closeDialog = useRef<HTMLDialogElement>(null);
  const isExpert = profile?.role === 'expert' && item.assigned_expert_id === profile.subject;
  const isAdmin = profile?.role === 'admin';
  const active = ['ASSIGNED', 'IN_REVIEW'].includes(item.status);
  const editable = active || item.status === 'PENDING';

  async function update(action: 'status' | 'respond' | 'assign', data: TicketUpdate) {
    setError(''); setBusy(true);
    try {
      await api.updateTicket(item.ticket_id, action, data);
      setResponse(''); setStaffId(''); refresh(action === 'respond' ? 'Expert response submitted.' : action === 'assign' ? 'Expert assignment updated.' : 'Case status updated.');
    } catch (exc) { setError(errorMessage(exc)); }
    finally { setBusy(false); }
  }

  return <div className="stack">
    <PanelHeading icon={ClipboardList} title={item.question} />
    <div className="actions"><StatusBadge status={item.status} />
      {item.priority === 'HIGH' && <span className="badge priority" lang="en">High priority</span>}</div>
    {profile?.role !== 'farmer' && <dl className="fact-grid" lang="en">
      {item.farmer_id && <div><dt>Farmer</dt><dd>{item.farmer_id}</dd></div>}
      {item.district && <div><dt>District</dt><dd>{item.district}</dd></div>}
      {item.category && <div><dt>Category</dt><dd>{item.category.replaceAll('_', ' ')}</dd></div>}
      {item.language && <div><dt>Language</dt><dd>{item.language}</dd></div>}
    </dl>}
    <p className="ticket-id">{item.ticket_id}<br /><small>{displayDate(item.created_at, language)}</small></p>
    <p>{item.message}</p>
    <Sources sources={item.evidence} />
    {item.status === 'PENDING' && item.language === 'mr' &&
      <p className="warning" lang="en">The supplied expert roster has no Marathi language match.</p>}
    {item.assigned_expert_id && <p lang="en">Assigned expert {item.assigned_expert_id}</p>}
    {item.expert_response && <blockquote>{item.expert_response}</blockquote>}
    {item.resolved_at && <p lang="en">Resolved {displayDate(item.resolved_at, language)}</p>}
    {!!item.history?.length && <section><h3 lang="en">Case timeline</h3><ol className="plain-list">{item.history.map((event,index) =>
      <li key={index}>{t(event.new_status)} · {displayDate(event.occurred_at, language)}</li>)}</ol></section>}
    {error && <p role="alert" className="warning" lang="en">{error}</p>}
    {isExpert && item.status === 'ASSIGNED' && <button disabled={busy} lang="en"
      onClick={() => update('status', { status: 'IN_REVIEW' })}>Start review</button>}
    {isExpert && active && <form className="field" lang="en" onSubmit={event => {
      event.preventDefault(); update('respond', { response: response.trim() });
    }}>
      <label htmlFor="expert-reply">Expert response</label>
      <textarea id="expert-reply" maxLength={3000} required value={response} onChange={e => setResponse(e.target.value)} />
      <button disabled={busy || !response.trim()}>Submit response</button>
    </form>}
    {isAdmin && editable && <form className="field" lang="en" onSubmit={event => {
      event.preventDefault(); update('assign', { expert_id: staffId });
    }}>
      <label htmlFor="expert-id">Expert ID</label>
      <input id="expert-id" pattern="S[0-9]{3}" required value={staffId} onChange={e => setStaffId(e.target.value.toUpperCase())} />
      <button disabled={busy}>Assign expert</button>
    </form>}
    {(isAdmin || isExpert) && item.status === 'ANSWERED' && <>
      <button className="subtle" disabled={busy} lang="en" onClick={() => closeDialog.current?.showModal()}>Close ticket</button>
      <dialog className="workspace-dialog" ref={closeDialog} aria-labelledby="close-ticket-title">
        <form method="dialog" className="stack">
          <h2 id="close-ticket-title">Close this expert request?</h2>
          <p className="muted">The expert response and case timeline will remain visible.</p>
          <div className="actions">
            <button className="subtle" autoFocus>Cancel</button>
            <button onClick={() => update('status', { status: 'CLOSED' })}>Confirm close</button>
          </div>
        </form>
      </dialog>
    </>}
  </div>;
}

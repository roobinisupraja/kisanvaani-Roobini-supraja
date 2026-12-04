'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useSession, useRemote, RemoteState, FarmerOnly } from './session';
import { displayDate } from './locale';
import { AnswerView } from './evidence';

export function Dashboard() {
  const { profile } = useSession();
  return profile.role === 'farmer' ? <FarmerDashboard /> : <section className="hero">
    <StaffWelcome />
  </section>;
}

function StaffWelcome() {
  const { t, profile } = useSession();
  return <><h1>{t('welcome')}</h1><p>{profile.name}</p><Link className="button" href="/support">{t('support')}</Link></>;
}

function FarmerDashboard() {
  const { profile, t, language, turns } = useSession();
  const overview = useRemote('/api/dashboard');
  const tickets = useRemote('/api/escalations?limit=5');
  const uploads = useRemote('/api/images?limit=4');
  const analyses = useRecentAnalyses(uploads.data);
  const open = tickets.data?.filter(item => ['PENDING', 'ASSIGNED', 'IN_REVIEW'].includes(item.status)) || [];
  return <>
    <section className="hero">
      <p>{profile.district}</p>
      <h1>{t('welcome')}</h1>
      <p>{profile.name}</p>
      <div className="actions">
        <Link className="button" href="/assistant">{t('ask')}</Link>
        <Link className="button subtle" href="/assistant#voice">{t('speak')}</Link>
        <Link className="button subtle" href="/crop-photo">{t('photo')}</Link>
      </div>
    </section>
    <RemoteState state={overview} />
    <div className="cards">
      <Snapshot title="weather" href="/weather" answer={overview.data?.weather} />
      <Snapshot title="market" href="/market" answer={overview.data?.market?.[0]} />
      <section className="panel"><h2><Link href="/schemes">{t('schemes')}</Link></h2>
        {overview.data?.schemes?.length ? <ul className="plain-list">{overview.data.schemes.map(s =>
          <li key={s.scheme_id} lang="en">{s.name}<br /><small>{s.current_document.split('/').at(-1)}</small></li>
        )}</ul> : <p className="muted">{overview.busy ? t('loading') : t('empty')}</p>}
      </section>
    </div>
    <div className="cards">
      <section className="panel"><h2><Link href="/assistant">{t('recent')}</Link></h2>
        {turns.length ? <ul className="plain-list">{turns.slice(-3).reverse().map(turn =>
          <li key={turn.id}>{turn.question}</li>)}</ul> : <p className="muted">{t('empty')}</p>}
      </section>
      <section className="panel"><h2><Link href="/crop-photo">{t('photoRecent')}</Link></h2>
        <RemoteState state={uploads} /><RemoteState state={analyses} />
        {analyses.data?.length ? <ul className="plain-list">{analyses.data.map(row => <li key={row.analysis_id}>
          <Link href={'/crop-photo?image_id=' + row.image_id}>{displayDate(row.created_at, language)}</Link>
          <p>{row.assistant.answer}</p></li>)}</ul> : !analyses.busy && !uploads.busy && <p className="muted">{t('empty')}</p>}
      </section>
      <section className="panel"><h2><Link href="/support">{t('requests')}</Link></h2><RemoteState state={tickets} />
        {open.length ? <ul className="plain-list">{open.map(row => <li key={row.ticket_id}>
          <Link href={'/support?ticket_id=' + row.ticket_id}>{row.question}</Link><br />
          <span className="badge">{t(row.status)}</span></li>)}</ul> : !tickets.busy && <p className="muted">{t('empty')}</p>}
      </section>
    </div>
  </>;
}

function useRecentAnalyses(uploads) {
  const { api } = useSession();
  const [state, setState] = useState({ data: [], busy: false, error: '' });
  const [version, setVersion] = useState(0);
  const ids = (uploads || []).map(row => row.image_id).join(',');
  useEffect(() => {
    if (!ids) { setState({ data: [], busy: false, error: '' }); return; }
    const controller = new AbortController();
    setState({ data: [], busy: true, error: '' });
    Promise.allSettled(ids.split(',').map(id =>
      api('/api/images/' + encodeURIComponent(id) + '/analyses?limit=3', { signal: controller.signal })
    )).then(results => {
      if (controller.signal.aborted) return;
      const data = results.flatMap(item => item.status === 'fulfilled' ? item.value : [])
        .sort((first, second) => second.created_at.localeCompare(first.created_at)).slice(0, 3);
      const error = results.find(item => item.status === 'rejected')?.reason.message || '';
      setState({ data, busy: false, error });
    });
    return () => controller.abort();
  }, [api, ids, version]);
  return { ...state, refresh: () => setVersion(value => value + 1) };
}

function Snapshot({ title, href, answer }) {
  const { t, language } = useSession();
  const hit = answer?.evidence?.[0];
  const facts = hit?.facts;
  return <section className="panel"><h2><Link href={href}>{t(title)}</Link></h2>
    {facts ? <>
      <p className="muted">{facts.district || [facts.mandi, facts.commodity].filter(Boolean).join(' · ')}</p>
      <div className="kpi">{title === 'weather' ? facts.temp_max_c + ' °C' : facts.modal_price}</div>
      <p lang="en">{title === 'weather' ? 'Rain chance ' + facts.rain_probability_pct + '%' : facts.unit}</p>
      {answer.outcome === 'caveat' && <p className="warning">{answer.answer}</p>}
      <small>{displayDate(facts.date || hit.source.date, language)} · {hit.source.path.split('/').at(-1)}</small>
    </> : <p className="muted">{t('empty')}</p>}
  </section>;
}

export function ResourcePage({ kind }) {
  return <FarmerOnly><Resource kind={kind} /></FarmerOnly>;
}
function Resource({ kind }) {
  const { t } = useSession();
  const overview = useRemote('/api/dashboard');
  const items = kind === 'weather' ? [overview.data?.weather].filter(Boolean) : overview.data?.market || [];
  return <div className="stack">
    <h1>{t(kind)}</h1><RemoteState state={overview} />
    {kind === 'schemes' ? overview.data?.schemes?.map(scheme => <section className="panel" key={scheme.scheme_id}>
      <h2 lang="en">{scheme.name}</h2><p>{scheme.current_document.split('/').at(-1)}</p>
      <Link className="button subtle" href="/assistant">{t('ask')}</Link>
    </section>) : items.map((answer, index) => <section className="panel" key={index}><AnswerView answer={answer} /></section>)}
    {overview.data && !(kind === 'schemes' ? overview.data.schemes.length : items.length) && <p>{t('empty')}</p>}
  </div>;
}

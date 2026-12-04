'use client';
import { displayDate } from './locale';
import { useSession } from './session';

export function Sources({ evidence = [] }) {
  const { t, language } = useSession();
  if (!evidence.length) return null;
  const unique = new Map(evidence.map(({ source }) => [
    JSON.stringify([source.path, source.record, source.date, source.page, source.section, source.version]), source
  ]));
  return <section aria-label={t('sources')}>
    <h3>{t('sources')}</h3>
    <ul className="source-list">{[...unique.values()].map((source, i) => <li key={i}>
      {source.path.split('/').at(-1)}
      {source.section && ' · ' + source.section}{source.page && ' · p. ' + source.page}
      {source.version && ' · v' + source.version}
      {source.date && ' · ' + displayDate(source.date, language)}
    </li>)}</ul>
  </section>;
}

export function AnswerView({ answer, facts = true }) {
  const { t } = useSession();
  if (!answer) return null;
  const flag = { caveat: 'warning', clarify: 'clarify', reject: 'blocked', escalate: 'support' }[answer.outcome];
  return <div className="stack">
    {flag && <span className="badge">{t(flag)}</span>}
    <p lang={answer.language === 'hi-en' ? 'hi' : answer.language}>{answer.answer}</p>
    {answer.photo?.vision?.observations?.length > 0 && <ul lang="en">
      {answer.photo.vision.observations.map((item, i) =>
        <li key={i}>{item.part.replaceAll('_', ' ')} · {item.symptom.replaceAll('_', ' ')}</li>)}
    </ul>}
    {facts && answer.evidence?.map(({ facts }, i) => Object.values(facts).some(v => v !== null) &&
      <dl key={i} className="fact-grid" lang="en">{Object.entries(facts).filter(([, value]) => value !== null)
        .map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{String(value)}</dd></div>)}</dl>)}
    <Sources evidence={answer.evidence} />
    {answer.escalation?.ticket_id && <div className="warning ticket-id">
      <strong>{t(answer.escalation.ticket_status)}</strong>
      <p>{answer.escalation.message}</p>{answer.escalation.ticket_id}
    </div>}
  </div>;
}

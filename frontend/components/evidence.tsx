import Link from 'next/link';
import type { ReactNode } from 'react';
import { BookOpen, ShieldAlert } from 'lucide-react';
import { displayDate, label } from '../lib/locale';
import { advisoryText, answerLocale } from '../lib/advisory-locale';
import type { Answer, Source } from '../lib/types';
import { useSession } from './session';
import { StatusBadge } from './primitives';

export function Sources({ sources = [] }: { sources?: Source[] }) {
  const { t, language } = useSession();
  if (!sources.length) return null;
  const unique = new Map(sources.map(source => [
    JSON.stringify([source.path, source.record, source.date, source.page, source.section, source.version]), source,
  ]));
  return <section className="sources" aria-label={t('sources')}>
    <h3><BookOpen size={16} aria-hidden /> {t('sources')}</h3>
    <ul className="source-list">{[...unique].map(([key, source]) => <li key={key}>
      {source.path.split('/').at(-1)}
      {source.section && ' · ' + source.section}{source.page && ' · p. ' + source.page}
      {source.version && ' · v' + source.version}
      {source.date && ' · ' + displayDate(source.date, language)}
    </li>)}</ul>
  </section>;
}

export function AnswerView({ answer, facts = true, showConfidence = false, details, citations }: {
  answer: Answer; facts?: boolean; showConfidence?: boolean; details?: ReactNode; citations?: ReactNode;
}) {
  const locale = answerLocale(answer.language);
  const t = (key: string) => label(locale, key);
  const flags = { caveat: 'warning', clarify: 'clarify', reject: 'blocked', escalate: 'support', answer: null };
  const flag = flags[answer.outcome];
  const observations = answer.photo?.vision?.observations ?? [];
  const warnings = [...new Set(answer.safety_decisions?.filter(item =>
    ['APPROVED_WITH_CAVEAT', 'REJECTED', 'ESCALATION_REQUIRED'].includes(item.code)).map(item => item.reason))];
  return <div className="answer-view stack" lang={locale}>
    <div className="actions">
      {flag && <span className="badge">{t(flag)}</span>}
      {showConfidence && typeof answer.confidence === 'number' &&
        <span className="badge" lang="en">Response confidence {Math.round(answer.confidence * 100)}%</span>}
    </div>
    <p lang={answer.language === 'hi-en' ? 'hi' : answer.language}>{answer.answer}</p>
    {!!observations.length && <ul className="plain-list">{observations.map((item, i) =>
      <li key={i}>{advisoryText(answer.language, item.part, item.part.replaceAll('_', ' '))} · {advisoryText(answer.language, item.symptom, item.symptom.replaceAll('_', ' '))}</li>)}</ul>}
    {facts && answer.evidence?.map(({ facts }, i) => Object.values(facts).some(v => v !== null) &&
      <dl key={i} className="fact-grid" lang="en">{Object.entries(facts).filter(([, value]) => value !== null)
        .map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{String(value)}</dd></div>)}</dl>)}
    {details}
    {!!warnings.length && <div className="warning">
      <h3><ShieldAlert size={17} aria-hidden /> {t('warning')}</h3>
      <ul>{locale === 'en' ? warnings.map(reason => <li key={reason}>{reason}</li>) :
        <li>{advisoryText(answer.language, 'Safety review: check with a field officer before acting.')}</li>}</ul>
    </div>}
    {citations ?? <Sources sources={answer.evidence?.map(({ source }) => source)} />}
    {answer.escalation?.ticket_id && <div className="warning ticket-id">
      {answer.escalation.ticket_status && <StatusBadge status={answer.escalation.ticket_status} />}
      <p>{answer.escalation.message}</p>
      <Link href={'/support?ticket_id=' + encodeURIComponent(answer.escalation.ticket_id)}>{t('support')}</Link>
    </div>}
  </div>;
}


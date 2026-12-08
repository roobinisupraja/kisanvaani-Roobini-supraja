import Link from 'next/link';
import { useState, type FormEvent } from 'react';
import type { Answer, FollowUpAnswer, FollowUpQuestion } from '../../lib/types';
import { advisoryText, answerLocale } from '../../lib/advisory-locale';
import { label as uiLabel } from '../../lib/locale';
import styles from './advisory-card.module.css';

const label = (value: string) => value.replaceAll('_', ' ');
const evidenceGaps = {
  unsupported_crop: 'This crop has no reviewed photo guide in the current knowledge pack. The photos and field notes below can help an expert assess it.',
  uncertain_photo: 'The photo lacks enough clear detail to use its signs for matching. A closer photo or your answers can help.',
  no_matching_signs: 'The signs recorded so far are too general to match a reviewed explanation. Check the affected part and look for the details below.',
  no_applicable_source: 'The recorded signs suggest useful checks, but no applicable guide section met the evidence threshold for naming a cause.',
  outside_guide_region: 'The reviewed guides for these signs cover other regions. Share the checks below with a field officer who knows local conditions.',
  retrieval_unavailable: 'We could not check the available guides. You can still use the inspection steps below or ask for expert help.',
};

export function AdvisoryCard({ answer, message, onFollowUp, disabled, submitting }: {
  answer: Answer; message?: string; onFollowUp?: (answers: FollowUpAnswer[]) => void;
  disabled?: boolean; submitting?: boolean;
}) {
  const advisory = answer.photo_advisory;
  const text = (key: string, english?: string) => advisoryText(answer.language, key, english);
  const locale = answerLocale(answer.language);
  const vision = answer.photo?.vision;
  const observations = vision?.observations ?? [];
  const explanations = advisory?.explanations ?? [];
  const checks = [...new Set(explanations.flatMap(item => item.checks))];
  const crop = advisory?.crop || answer.photo?.crop;
  const retake = !message && (answer.photo?.status === 'retake' ||
    (answer.photo?.status === 'uncertain' && !advisory));
  const needsCrop = answer.safety_decisions?.some(item => item.reason === 'need_crop');
  const questions = onFollowUp ? advisory?.follow_up_questions ?? [] : [];
  const followUp = questions.length > 0;
  const status = followUp ? 'More details needed' : advisory?.evidence_status === 'limited' ? 'Evidence limited' :
    retake ? 'Clearer photo needed' : needsCrop ? 'Crop details needed' : 'Expert review required';
  const ticket = answer.escalation?.ticket_id;

  return <div className={styles.card} lang={locale}>
    <div className={styles.summary}>
      {crop && <strong className={styles.crop}>{text(crop)}</strong>}
      <span className="badge">{text(status)}</span>
    </div>
    {message && <p role="status">{message}</p>}
    {explanations.length > 0 ? <section>
      <h3>{text('What could be causing the damage?')}</h3>
      <p>{text('These possibilities come from synthetic training guides. A field officer can confirm the cause.')}</p>
      {advisory?.comparison && <p>{advisory.comparison}</p>}
      <div className={styles.matches}>
        {explanations.map(item => <div key={JSON.stringify(item.source)} className={styles.match}>
          <h4>{item.title}{item.category && <small className={styles.category}>{text(item.category === 'pest' ? 'Possible pest damage' : 'Possible disease')}</small>}</h4>
          {item.rationale && <p>{item.rationale}</p>}
          {!!item.matching_signs.length && <p><strong>{text('Seen in the photo')}</strong> {item.matching_signs.join(' ')}</p>}
          {!!item.reported_signs?.length && <p><strong>{text('Signs you reported')}</strong> {item.reported_signs.join(' ')}</p>}
          {!!item.reported_absent_signs?.length && <p><strong>{text('You did not see')}</strong> {item.reported_absent_signs.join(' ')}</p>}
          {!!item.unverified_signs.length && <p><strong>{text('Still to check')}</strong> {item.unverified_signs.join(' ')}</p>}
        </div>)}
      </div>
    </section> : !message && !retake && !needsCrop && <section>
      <h3>{text('What could be causing the damage?')}</h3>
      <p>{advisory?.evidence_gap ? text(advisory.evidence_gap, evidenceGaps[advisory.evidence_gap]) :
        text('The available guides did not provide enough matching evidence to explain the damage.')}</p>
    </section>}
    {!!checks.length && <section>
      <h3>{text('What to inspect')}</h3>
      <ul className={styles.list}>{checks.map(check => <li key={check}>{check}</li>)}</ul>
    </section>}
    {onFollowUp && followUp && <Questionnaire questions={questions} onSubmit={onFollowUp}
      disabled={disabled} submitting={submitting} text={text} />}
    {!!answer.photo?.follow_up_answers?.length && <p className="muted">{text('Farmer follow-up answers were considered.')}</p>}
    <section className={styles.next}>
      <h3>{text('What to do now')}</h3>
      {advisory?.inspection_steps?.length ? <ul className={styles.list}>
        {advisory.inspection_steps.map(step => <li key={step}>{step}</li>)}
      </ul> : <p>{text(needsCrop ? 'Select the crop and run the analysis again.' :
        'Take a close-up of the affected part and a wider photo of the plant. Share both with a field officer.')}</p>}
      <h3>{text('When to contact an expert')}</h3>
      <p>{text('Contact a field officer if the damage is spreading, affects several plants, or you are considering treatment. Share your photos and field notes.')}</p>
      {ticket ? <Link href={'/support?ticket_id=' + encodeURIComponent(ticket)}>{text('View your expert support request')}</Link> :
        answer.outcome === 'escalate' && <Link href="/support">{uiLabel(locale, 'support')}</Link>}
      <p className="muted">{text('Use verified local guidance before treating.')}</p>
    </section>
    <section>
      <h3>{text('What the image shows')}</h3>
      {observations.length ? <ul className={styles.list}>
        {observations.map((item, index) => <li key={index}>
          <strong>{text(item.part, label(item.part))} · {text(item.symptom, label(item.symptom))}</strong>
          <span>{[
            item.severity && `${text(item.severity)} ${text('visible damage')}`,
            item.affected_areas && text('about {count} affected areas',
              item.affected_areas === 1 ? 'about {count} affected area' : 'about {count} affected areas')
              .replace('{count}', item.affected_areas.toLocaleString(locale)),
            item.distribution && (locale === 'en' ? `${item.distribution} in the photo` :
              `${text('in the photo')} ${text(item.distribution)}`),
          ].filter(Boolean).join(' · ')}</span>
        </li>)}
      </ul> : <p>{text('No usable observations were recorded.')}</p>}
      {vision?.detail_quality && <p className="muted">{text('Photo detail')} · {text(vision.detail_quality)}</p>}
      {answer.photo?.status === 'uncertain' && <p className="muted">{text('These photo observations are uncertain.')}</p>}
      {!!vision?.limitations?.length && <p className="muted">{text('Photo limits')} · {vision.limitations.map(key => text(key, label(key))).join(', ')}</p>}
    </section>
    {!!explanations.length && <section>
      <h3>{uiLabel(locale, 'sources')}</h3>
      <div className={styles.matches}>
        {explanations.map(item => <div key={JSON.stringify(item.source)} className={styles.match}>
          <details>
            <summary>{text('View source')}</summary>
            <p>{text('Synthetic training reference')} · {item.source.path.split('/').at(-1)} · {item.source.section}
              {item.source.page != null && ` · ${text('page')} ${item.source.page}`}
              {item.source.version != null && ` · ${text('version')} ${item.source.version}`}</p>
            {(item.publisher || item.regions?.length || item.source.date) && <p>
              {[item.publisher, item.regions?.join(', '), item.source.date && `${text('Effective')} ${item.source.date}`]
                .filter(Boolean).join(' · ')}
            </p>}
          </details>
        </div>)}
      </div>
    </section>}
  </div>;
}

function Questionnaire({ questions, onSubmit, disabled, submitting, text }: {
  questions: FollowUpQuestion[]; onSubmit: (answers: FollowUpAnswer[]) => void;
  disabled?: boolean; submitting?: boolean; text: (key: string) => string;
}) {
  const [checked, setChecked] = useState<Record<string, string[]>>({});
  const [empty, setEmpty] = useState(false);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled) return;
    const data = new FormData(event.currentTarget);
    const answers = questions.flatMap<FollowUpAnswer>(question => {
      const values = data.getAll(question.id).map(String).filter(value => value.trim());
      if (!values.length) return [];
      return [{ question_id: question.id, ...(question.kind === 'text' ? { text: values[0].trim() } : { choices: values }) }];
    });
    setEmpty(!answers.length);
    if (answers.length) onSubmit(answers);
  }

  return <form className={styles.questionnaire} onSubmit={submit}>
    <h3>{text('Tell us what you see')}</h3>
    <p>{text('Your answers help us look for matching evidence. A field officer can confirm the cause.')}</p>
    {questions.map(question => <fieldset key={question.id} disabled={disabled}>
      <legend>{question.prompt}</legend>
      {question.kind === 'text' ? <><textarea aria-label={question.prompt} name={question.id} maxLength={240} rows={2} />
        <small>{text('Saved with this analysis. Only the listed choices are used to match guide signs.')}</small></> :
        question.options.map(option => {
          const exclusive = option.id === 'not_sure' || option.id === 'none';
          const multiple = question.kind === 'multiple';
          const selections = checked[question.id] ?? [];
          return <label key={option.id} className={styles.option}>
            <input type={multiple ? 'checkbox' : 'radio'} name={question.id} value={option.id}
              {...(multiple ? { checked: selections.includes(option.id), onChange: event => {
                const selected = event.target.checked;
                setChecked(current => ({ ...current, [question.id]: !selected ? selections.filter(id => id !== option.id) :
                  exclusive ? [option.id] : [...selections.filter(id => id !== 'not_sure' && id !== 'none'), option.id] }));
              } } : {})} />
            {option.label}
          </label>;
        })}
    </fieldset>)}
    {empty && <p role="alert">{text('Choose an answer or select Not sure.')}</p>}
    <div className="actions"><button disabled={disabled}>{text(submitting ? 'Checking answers…' : 'Check my answers')}</button></div>
  </form>;
}

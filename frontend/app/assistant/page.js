'use client';

import { Suspense, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { AnswerView } from '../ui/evidence';
import { FarmerOnly, useSession } from '../ui/session';
import { Playback, Recorder } from '../ui/recording';

export default function AssistantPage() {
  return <FarmerOnly><Suspense><Assistant /></Suspense></FarmerOnly>;
}

function Assistant() {
  const { api, language, turns, addTurn, t } = useSession();
  const params = useSearchParams();
  const [image, setImage] = useState(params.get('image_id') || '');
  const [question, setQuestion] = useState('');
  const [clip, setClip] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [speech, setSpeech] = useState(null);

  async function submit(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text) return;
    setBusy(true); setError('');
    try {
      const answer = await api('/api/assistant', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, language, ...(image && { image_id: image }) }) });
      addTurn({ question: text, answer });
      setQuestion('');
    } catch (exc) { setError(exc.message); }
    finally { setBusy(false); }
  }

  async function sendAudio() {
    if (!clip) return;
    setBusy(true); setError(''); setSpeech(null);
    try {
      const query = new URLSearchParams({ language });
      if (image) query.set('image_id', image);
      const form = new FormData();
      form.append('file', clip);
      const payload = await api('/api/voice/ask?' + query, { method: 'POST', body: form });
      if (payload.assistant) {
        addTurn({ question: payload.speech.transcript, answer: payload.assistant, audio: payload.audio,
          audioStatus: payload.audio_status });
        setClip(null);
      } else {
        setSpeech(payload.speech);
        if (payload.speech?.transcript) setQuestion(payload.speech.transcript);
      }
    } catch (exc) { setError(exc.message); }
    finally { setBusy(false); }
  }

  return <div className="stack">
    <h1>{t('assistant')}</h1>
    {image && <div className="panel actions" lang="en"><span>Photo attached</span>
      <button className="subtle" onClick={() => setImage('')}>Remove photo</button>
    </div>}
    {error && <p className="warning" role="alert" lang="en">{error}</p>}
    <form className="panel stack" onSubmit={submit}>
      <div className="field"><label htmlFor="question">{t('question')}</label>
        <textarea id="question" rows={3} maxLength={1500} value={question} onChange={e => setQuestion(e.target.value)} />
      </div>
      <div className="actions">
        <button disabled={busy || !question.trim()}>{busy ? t('loading') : t('send')}</button>
        {!!turns.length && <button type="button" className="subtle" lang="en"
          onClick={() => setQuestion(turns.at(-1).question)}>Edit last question</button>}
      </div>
    </form>
    <section className="panel stack" id="voice">
      <h2>{t('speak')}</h2>
      <div className="actions">
        <Recorder onReady={setClip} disabled={busy} />
        <label className="file-button" lang="en">Upload WAV
          <input type="file" accept=".wav,audio/wav" onChange={e => setClip(e.target.files[0] || null)} disabled={busy} />
        </label>
      </div>
      {clip && <div className="actions" lang="en"><span>{clip.name}</span>
        <button disabled={busy} onClick={sendAudio}>Send audio</button></div>}
      {speech?.message && <p className="warning" role="status" lang={speech.language || 'en'}>{speech.message}</p>}
    </section>
    <section className="stack" aria-live="polite" aria-label={t('recent')}>
      {turns.slice().reverse().map(turn => <article className="panel" key={turn.id}>
        <h2>{turn.question}</h2><AnswerView answer={turn.answer} />
        <Playback audio={turn.audio} />
        {turn.audioStatus === 'unavailable' && <p className="muted" lang="en">Audio is unavailable. The answer is shown above.</p>}
      </article>)}
      {!turns.length && <p className="muted">{t('empty')}</p>}
    </section>
  </div>;
}

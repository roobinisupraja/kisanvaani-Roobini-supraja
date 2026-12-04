'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import styles from './photo.module.css';

function message(payload) {
  return typeof payload?.detail === 'string' ? payload.detail
    : payload?.detail?.message || 'The request could not be completed.';
}

export default function CropPhoto() {
  const [token, setToken] = useState('');
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [crop, setCrop] = useState('');
  const [language, setLanguage] = useState('');
  const [question, setQuestion] = useState('');
  const [receipt, setReceipt] = useState(null);
  const [answer, setAnswer] = useState(null);
  const [progress, setProgress] = useState(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function choose(event) {
    setFile(event.target.files[0] || null);
    setPreview('');
    setReceipt(null);
    setAnswer(null);
    setError('');
  }

  function upload(event) {
    event.preventDefault();
    if (!file || !token.trim()) return;
    setBusy('upload');
    setError('');
    setProgress(0);
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/images');
    xhr.setRequestHeader('Authorization', 'Bearer ' + token.trim());
    xhr.responseType = 'json';
    xhr.timeout = 60000;
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) setProgress(Math.round(100 * event.loaded / event.total));
    };
    xhr.onload = () => {
      setBusy('');
      setProgress(null);
      if (xhr.status === 201) {
        setReceipt(xhr.response);
        setAnswer(null);
      } else setError(message(xhr.response));
    };
    xhr.onerror = xhr.ontimeout = () => {
      setBusy('');
      setProgress(null);
      setError('Upload interrupted. Check your connection and try again.');
    };
    const data = new FormData();
    data.append('file', file);
    xhr.send(data);
  }

  async function analyze(event) {
    event.preventDefault();
    setBusy('analysis');
    setError('');
    setAnswer(null);
    try {
      const result = await fetch('/api/images/' + receipt.image_id + '/analyze', {
        method: 'POST',
        headers: { 'Authorization': 'Bearer ' + token.trim(), 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...(crop.trim() ? { crop: crop.trim() } : {}),
          ...(question.trim() ? { question: question.trim() } : {}),
          ...(language ? { language } : {}),
        }),
      });
      const payload = await result.json();
      if (!result.ok) throw new Error(message(payload));
      setAnswer(payload.assistant);
    } catch (exc) {
      setError(exc.message || 'Analysis failed. Try again.');
    } finally {
      setBusy('');
    }
  }

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <Link href="/">KisanVaani</Link>
        <h1>Crop photo check</h1>
      </header>
      <div className={styles.layout}>
        <form className={styles.panel} onSubmit={upload}>
          <label htmlFor="token">Farmer session token</label>
          <input id="token" type="password" value={token} onChange={e => setToken(e.target.value)}
                 autoComplete="off" required disabled={!!busy} />
          {preview && <img className={styles.preview} src={preview} alt="Selected crop photo preview" />}
          <div className={styles.actions}>
            <label className={styles.pick}>
              Choose JPEG or PNG
              <input type="file" accept="image/jpeg,image/png" onChange={choose} disabled={!!busy} />
            </label>
            <label className={styles.pick}>
              Use camera
              <input type="file" accept="image/jpeg,image/png" capture="environment"
                     onChange={choose} disabled={!!busy} />
            </label>
          </div>
          <button disabled={!file || !token.trim() || !!busy}>Check photo quality</button>
          {progress !== null && <progress aria-label="Upload progress" value={progress} max={100} />}
        </form>
        <section className={styles.panel} aria-live="polite">
          {error && <p role="alert" className={styles.warning}>{error}</p>}
          {receipt?.quality.status === 'retake' && <>
            <h2>Retake the photo</h2>
            <ul className={styles.warning}>{receipt.guidance.map(note => <li key={note}>{note}</li>)}</ul>
          </>}
          {receipt?.quality.status === 'pass' && <form className={styles.fields} onSubmit={analyze}>
            <h2>Ask about this photo</h2>
            <label htmlFor="crop">Crop</label>
            <input id="crop" value={crop} onChange={e => setCrop(e.target.value)} maxLength={70} />
            <label htmlFor="question">Question (optional)</label>
            <textarea id="question" value={question} onChange={e => setQuestion(e.target.value)} maxLength={1500} />
            <label htmlFor="language">Answer language</label>
            <select id="language" value={language} onChange={e => setLanguage(e.target.value)}>
              <option value="">Farmer preference</option><option value="en">English</option>
              <option value="hi">हिन्दी</option><option value="mr">मराठी</option>
              <option value="ta">தமிழ்</option><option value="te">తెలుగు</option>
            </select>
            <button disabled={!!busy || !token.trim()}>{busy === 'analysis' ? 'Checking…' : 'Analyze photo'}</button>
          </form>}
          {!receipt && !error && <p>Choose a photo with the affected part in focus.</p>}
          {answer && <article className={styles.result} lang={answer.language}>
            <h2>Crop guidance</h2>
            <p>{answer.answer}</p>
            {!!answer.photo?.vision?.observations.length && <ul aria-label="Visible observations">
              {answer.photo.vision.observations.map(({part, symptom}, index) =>
                <li key={index}>{part.replaceAll('_', ' ')} · {symptom.replaceAll('_', ' ')}</li>)}
            </ul>}
            {!!answer.evidence.length && <ul aria-label="Sources">
              {answer.evidence.map(({source}, index) => <li key={index}>
                {source.path.split('/').at(-1)}{source.section ? ' · ' + source.section : ''}
                {source.page ? ' · p. ' + source.page : ''}
              </li>)}
            </ul>}
            {answer.escalation?.ticket_id && <p className={styles.notice}>
              {answer.escalation.message}<br />{answer.escalation.ticket_id}
            </p>}
          </article>}
        </section>
      </div>
    </main>
  );
}

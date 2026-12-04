'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Suspense, useEffect, useState } from 'react';
import { AnswerView } from '../ui/evidence';
import { displayDate } from '../ui/locale';
import { FarmerOnly, RemoteState, useRemote, useSession } from '../ui/session';

export default function CropPhotoPage() {
  return <FarmerOnly><Suspense><CropPhoto /></Suspense></FarmerOnly>;
}

function CropPhoto() {
  const { api, uploadPhoto, language, t } = useSession();
  const params = useSearchParams();
  const [selected, setSelected] = useState(params.get('image_id') || '');
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [crop, setCrop] = useState('');
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState('');
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState('');
  const uploads = useRemote('/api/images?limit=20');
  const receipt = useRemote(selected ? '/api/images/' + encodeURIComponent(selected) : null);
  const history = useRemote(selected ? '/api/images/' + encodeURIComponent(selected) + '/analyses' : null);

  useEffect(() => {
    if (!file) { setPreview(''); return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function choose(event) {
    setFile(event.target.files[0] || null);
    setSelected('');
    setError('');
  }

  async function upload(event) {
    event.preventDefault();
    if (!file) return;
    setBusy('upload'); setProgress(0); setError('');
    try {
      const result = await uploadPhoto(file, setProgress);
      setSelected(result.image_id);
      uploads.refresh();
    } catch (exc) { setError(exc.message); }
    finally { setBusy(''); setProgress(null); }
  }

  async function analyze(event) {
    event.preventDefault();
    setBusy('analysis'); setError('');
    try {
      await api('/api/images/' + encodeURIComponent(selected) + '/analyze', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ language, ...(crop.trim() && { crop: crop.trim() }),
          ...(question.trim() && { question: question.trim() }) }),
      });
      history.refresh();
    } catch (exc) { setError(exc.message); }
    finally { setBusy(''); }
  }

  return <div className="stack">
    <h1>{t('photo')}</h1>
    {error && <p role="alert" className="warning" lang="en">{error}</p>}
    <div className="photo-layout">
      <div className="stack">
        <form className="panel stack" onSubmit={upload}>
          {preview && <img className="photo-preview" src={preview} alt="Selected crop photo preview" />}
          <div className="actions" lang="en">
            <label className="file-button">Choose JPEG or PNG
              <input type="file" accept="image/jpeg,image/png" onChange={choose} disabled={!!busy} />
            </label>
            <label className="file-button">Use camera
              <input type="file" accept="image/jpeg,image/png" capture="environment" onChange={choose} disabled={!!busy} />
            </label>
          </div>
          <button disabled={!file || !!busy} lang="en">Check photo quality</button>
          {progress !== null && <progress value={progress} max={100} aria-label="Upload progress" />}
        </form>
        <section className="panel"><h2>{t('photoRecent')}</h2><RemoteState state={uploads} />
          {uploads.data?.length ? <ul className="plain-list">{uploads.data.map(item => <li key={item.image_id}>
            <button className="subtle ticket-choice" aria-pressed={selected === item.image_id} disabled={!!busy}
              onClick={() => { setSelected(item.image_id); setFile(null); setError(''); }}>
              {displayDate(item.created_at, language)} · {item.quality.width} × {item.quality.height}
            </button>
          </li>)}</ul> : uploads.data && <p>{t('empty')}</p>}
        </section>
      </div>
      <div className="stack">
        <section className="panel">
          <RemoteState state={receipt} />
          {receipt.data?.quality.status === 'retake' && <div className="warning" role="status">
            <h2 lang="en">Retake the photo</h2><ul>{receipt.data.guidance.map(note => <li key={note}>{note}</li>)}</ul>
          </div>}
          {receipt.data?.quality.status === 'pass' && <form className="stack" onSubmit={analyze}>
            <div className="field"><label lang="en" htmlFor="crop-name">Crop</label>
              <input id="crop-name" maxLength={70} value={crop} onChange={e => setCrop(e.target.value)} /></div>
            <div className="field"><label htmlFor="photo-question">{t('question')}</label>
              <textarea id="photo-question" maxLength={1500} value={question} onChange={e => setQuestion(e.target.value)} /></div>
            <div className="actions"><button disabled={!!busy} lang="en">
              {busy === 'analysis' ? 'Checking…' : 'Analyze photo'}</button>
              <Link className="button subtle" href={'/assistant?image_id=' + encodeURIComponent(selected)}>{t('ask')}</Link>
            </div>
          </form>}
          {!selected && <p lang="en">Place the affected part in the center of the photo.</p>}
        </section>
        <RemoteState state={history} />
        {history.data?.map(row => <article key={row.analysis_id} className="panel">
          <p className="muted">{displayDate(row.created_at, language)}</p><AnswerView answer={row.assistant} />
        </article>)}
      </div>
    </div>
  </div>;
}

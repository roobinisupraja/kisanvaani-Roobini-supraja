'use client';
import { useEffect, useRef, useState } from 'react';

export function encodeWave(chunks, inputRate) {
  const length = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  const input = new Float32Array(length);
  let offset = 0;
  for (const chunk of chunks) { input.set(chunk, offset); offset += chunk.length; }
  const target = 16000;
  const ratio = inputRate / target;
  const frames = Math.floor(length / ratio);
  const output = new ArrayBuffer(44 + 2 * frames);
  const view = new DataView(output);
  const write = (start, text) => [...text].forEach((c, i) => view.setUint8(start + i, c.charCodeAt(0)));
  write(0, 'RIFF'); view.setUint32(4, output.byteLength - 8, true);
  write(8, 'WAVE'); write(12, 'fmt '); view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, target, true); view.setUint32(28, target * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  write(36, 'data'); view.setUint32(40, frames * 2, true);
  for (let i = 0; i < frames; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.max(start + 1, Math.floor((i + 1) * ratio));
    let sum = 0;
    for (let j = start; j < end; j++) sum += input[j];
    const sample = Math.max(-1, Math.min(1, sum / (end - start)));
    view.setInt16(44 + i * 2, sample < 0 ? sample * 32768 : sample * 32767, true);
  }
  return new File([output], 'recording.wav', { type: 'audio/wav' });
}

function close(current) {
  if (!current) return;
  current.stream?.getTracks().forEach(track => track.stop());
  current.node?.disconnect();
  if (current.context && current.context.state !== 'closed') current.context.close().catch(() => {});
}

export function Recorder({ onReady, disabled }) {
  const active = useRef(null);
  const generation = useRef(0);
  const [state, setState] = useState('idle');
  const [error, setError] = useState('');
  useEffect(() => () => {
    generation.current++;
    close(active.current);
    active.current = null;
  }, []);

  function stop() {
    const captured = active.current;
    if (!captured) return;
    generation.current++;
    active.current = null;
    close(captured);
    setState('idle');
    if (captured.samples >= captured.rate / 5) onReady(encodeWave(captured.chunks, captured.rate));
    else setError('Record for a little longer, or upload a WAV file.');
  }

  async function start() {
    setError('');
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!navigator.mediaDevices?.getUserMedia || !Audio || !window.AudioWorkletNode) {
      setError('Microphone recording needs a secure origin and a supported browser. You can upload a WAV file or type.');
      return;
    }
    const attempt = ++generation.current;
    const captured = { chunks: [], samples: 0 };
    active.current = captured;
    setState('starting');
    try {
      captured.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (attempt !== generation.current) { close(captured); return; }
      captured.context = new Audio();
      captured.rate = captured.context.sampleRate;
      await captured.context.audioWorklet.addModule('/capture-pcm.js');
      await captured.context.resume();
      if (attempt !== generation.current) { close(captured); return; }
      const source = captured.context.createMediaStreamSource(captured.stream);
      captured.node = new AudioWorkletNode(captured.context, 'capture-pcm');
      captured.node.port.onmessage = ({ data }) => {
        if (active.current !== captured) return;
        const remaining = Math.floor(25 * captured.rate) - captured.samples;
        captured.chunks.push(data.subarray(0, remaining));
        captured.samples += Math.min(remaining, data.length);
        if (captured.samples >= 25 * captured.rate) stop();
      };
      source.connect(captured.node);
      captured.node.connect(captured.context.destination);
      setState('recording');
    } catch (exc) {
      close(captured);
      if (attempt !== generation.current) return;
      active.current = null;
      setState('idle');
      setError(exc.name === 'NotAllowedError' ? 'Microphone permission denied. Upload WAV or type your question.'
        : 'Microphone unavailable. Upload WAV or type your question.');
    }
  }

  return <div lang="en">
    <button type="button" className="subtle" disabled={disabled || state === 'starting'}
      onClick={state === 'recording' ? stop : start}>
      {state === 'recording' ? 'Stop recording' : state === 'starting' ? 'Waiting for microphone…' : 'Record question'}
    </button>
    {state === 'recording' && <p role="status">Recording ends after 25 seconds.</p>}
    {error && <p className="warning" role="alert">{error}</p>}
  </div>;
}

export function Playback({ audio }) {
  const [url, setUrl] = useState('');
  useEffect(() => {
    if (!audio || audio.encoding !== 'base64' || audio.media_type !== 'audio/wav') return;
    let objectUrl;
    try {
      const bytes = Uint8Array.from(atob(audio.data), char => char.charCodeAt(0));
      objectUrl = URL.createObjectURL(new Blob([bytes], { type: 'audio/wav' }));
      setUrl(objectUrl);
    } catch { setUrl(''); }
    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [audio]);
  return url ? <audio controls aria-label="Spoken answer" src={url} /> : null;
}

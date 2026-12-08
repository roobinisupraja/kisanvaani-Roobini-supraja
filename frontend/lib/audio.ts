export function encodeWave(chunks: ArrayBuffer[]) {
  const bytes = chunks.reduce((sum, chunk) => sum + chunk.byteLength, 0);
  const target = 16000;
  const output = new ArrayBuffer(44);
  const view = new DataView(output);
  const write = (start: number, text: string) => [...text].forEach((c, i) => view.setUint8(start + i, c.charCodeAt(0)));
  write(0, 'RIFF'); view.setUint32(4, 36 + bytes, true);
  write(8, 'WAVE'); write(12, 'fmt '); view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, target, true); view.setUint32(28, target * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  write(36, 'data'); view.setUint32(40, bytes, true);
  return new File([output, ...chunks], 'recording.wav', { type: 'audio/wav' });
}

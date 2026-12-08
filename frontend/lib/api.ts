import type { Analysis, Answer, FollowUpAnswer, ImageReceipt, Language, Overview, Profile, Ticket, TicketUpdate, VoiceAnswer } from './types';

function detail(payload: unknown) {
  const value = payload && typeof payload === 'object' && 'detail' in payload ? payload.detail : null;
  if (typeof value === 'string') return value;
  if (value && typeof value === 'object' && 'message' in value && typeof value.message === 'string') return value.message;
  return 'The request could not be completed.';
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : 'The request could not be completed.';
}

function json(payload: object): RequestInit {
  return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) };
}

export class ApiError extends Error {
  constructor(readonly status: number, message: string, readonly code?: string) {
    super(message);
  }
}

const sessionHeader = 'X-KisanVaani-Session';

async function sessionRequest(method: 'GET' | 'POST' | 'DELETE', token?: string): Promise<Profile> {
  const headers = new Headers({ [sessionHeader]: '1' });
  if (token) headers.set('Authorization', 'Bearer ' + token);
  const response = await fetch('/api/session', { method, headers, cache: 'no-store', credentials: 'same-origin' });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const code = typeof payload?.detail?.code === 'string' ? payload.detail.code : undefined;
    throw new ApiError(response.status, detail(payload), code);
  }
  return payload as Profile;
}

export const restoreSession = () => sessionRequest('GET');
export const startSession = (token: string) => sessionRequest('POST', token);
export async function endSession() { await sessionRequest('DELETE'); }

export function createApi(isActive: () => boolean, onExpired: () => void, guest = false) {
  const farmerApi = guest ? '/api/public' : '/api';

  async function request<T>(path: string, options?: RequestInit): Promise<T> {
    const headers = new Headers(options?.headers);
    if (options?.method === 'POST') headers.set(sessionHeader, '1');
    const response = await fetch(path, { ...options, cache: 'no-store', credentials: 'same-origin', headers });
    const payload = await response.json().catch(() => null);
    if (!isActive()) throw new Error('Session changed.');
    if (response.status === 401) onExpired();
    if (!response.ok) throw new Error(detail(payload));
    return payload as T;
  }

  function uploadPhoto(file: File, onProgress: (value: number) => void): Promise<ImageReceipt> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', farmerApi + '/images');
      xhr.setRequestHeader(sessionHeader, '1');
      xhr.responseType = 'json';
      xhr.timeout = 60000;
      xhr.upload.onprogress = e => {
        if (e.lengthComputable && isActive()) onProgress(Math.round(e.loaded * 100 / e.total));
      };
      xhr.onload = () => {
        if (!isActive()) { reject(new Error('Session changed.')); return; }
        if (xhr.status === 401) onExpired();
        if (xhr.status === 201) resolve(xhr.response as ImageReceipt);
        else reject(new Error(detail(xhr.response)));
      };
      xhr.onerror = xhr.ontimeout = () => reject(new Error('Upload interrupted. Try again.'));
      const data = new FormData();
      data.append('file', file);
      xhr.send(data);
    });
  }

  const image = (id: string) => farmerApi + '/images/' + encodeURIComponent(id);
  const ticket = (id: string) => '/api/escalations/' + encodeURIComponent(id);

  return {
    overview: () => request<Overview>(farmerApi + '/dashboard'),
    images: (limit: number) => request<ImageReceipt[]>(farmerApi + '/images?limit=' + limit),
    image: (id: string) => request<ImageReceipt>(image(id)),
    analyses: (id: string, limit?: number) => request<Analysis[]>(image(id) + '/analyses' + (limit ? '?limit=' + limit : '')),
    tickets: (limit?: number) => request<Ticket[]>('/api/escalations' + (limit ? '?limit=' + limit : '')),
    ticket: (id: string) => request<Ticket>(ticket(id)),
    updateTicket: (id: string, action: 'status' | 'respond' | 'assign', data: TicketUpdate) =>
      request<Ticket>(ticket(id) + '/' + action, json(data)),
    ask: (text: string, language: Language | undefined, image_id: string) =>
      request<Answer>(farmerApi + '/assistant', json({ text, language, ...(image_id && { image_id }) })),
    voiceLimits: () => request<{ max_upload_bytes: number }>(farmerApi + '/voice/limits'),
    voice: async (clip: File, language: Language | undefined, imageId: string) => {
      const query = new URLSearchParams();
      if (language) query.set('language', language);
      if (imageId) query.set('image_id', imageId);
      const body = new FormData();
      body.append('file', clip);
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(new DOMException('Voice request timed out', 'TimeoutError')), 145_000);
      try {
        return await request<VoiceAnswer>(farmerApi + '/voice/ask?' + query, {
          method: 'POST', body, signal: controller.signal,
        });
      } finally {
        clearTimeout(timeout);
      }
    },
    uploadPhoto,
    analyze: (id: string, input: { language?: Language; crop?: string; question?: string;
      follow_up?: { analysis_id: string; answers: FollowUpAnswer[] } }) =>
      request<Analysis>(image(id) + '/analyze', json(input)),
  };
}
export type Api = ReturnType<typeof createApi>;


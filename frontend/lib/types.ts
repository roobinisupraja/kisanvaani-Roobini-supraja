import type { languages } from './locale';

export type Language = keyof typeof languages;
export type AnswerLanguage = Language | 'hi-en';
export type Role = 'farmer' | 'expert' | 'field_officer' | 'admin';
export interface Profile {
  subject: string;
  name: string;
  district: string | null;
  language: AnswerLanguage;
  role: Role;
}
export interface Source {
  path: string;
  date?: string | null;
  record?: string | null;
  page?: number | null;
  section?: string | null;
  version?: number | null;
}
export interface Evidence {
  source: Source;
  facts: Record<string, string | number | boolean | null>;
}
export type TicketStatus = 'PENDING' | 'ASSIGNED' | 'IN_REVIEW' | 'ANSWERED' | 'CLOSED';
export interface Answer {
  answer: string;
  language: AnswerLanguage;
  outcome: 'answer' | 'caveat' | 'clarify' | 'escalate' | 'reject';
  evidence: Evidence[];
  confidence?: number;
  escalation?: { ticket_id?: string | null; ticket_status?: TicketStatus | null; message?: string | null } | null;
  safety_decisions?: { code: string; reason: string }[];
  photo?: { vision?: { observations?: { part: string; symptom: string }[] } | null } | null;
}
export interface AudioPayload { data: string; encoding: 'base64'; media_type: 'audio/wav' }
export interface Speech { transcript: string; language?: AnswerLanguage | null; message?: string | null }
export interface VoiceAnswer {
  speech: Speech;
  assistant?: Answer | null;
  audio?: AudioPayload | null;
  audio_status: 'ready' | 'unavailable' | 'not_requested';
}
export interface Turn {
  id: number;
  conversationId: string;
  createdAt: number;
  question: string;
  answer: Answer;
  audio?: AudioPayload | null;
  audioStatus?: VoiceAnswer['audio_status'];
}
export interface ImageReceipt {
  image_id: string;
  quality: { status: 'pass' | 'retake'; width: number; height: number };
  guidance: string[];
  created_at: string;
}
export interface Analysis { analysis_id: string; image_id: string; created_at: string; assistant: Answer }
export interface Scheme { scheme_id: string; name: string; current_document: string }
export interface Overview { weather: Answer | null; market: Answer[]; schemes: Scheme[] }
export interface Ticket {
  ticket_id: string;
  farmer_id: string;
  district: string;
  question: string;
  language: AnswerLanguage;
  category: string;
  assigned_expert_id: string | null;
  evidence: Source[];
  priority: 'NORMAL' | 'HIGH';
  status: TicketStatus;
  created_at: string;
  resolved_at: string | null;
  expert_response: string | null;
  message: string;
  history: { new_status: TicketStatus; occurred_at: string }[];
}
export type TicketUpdate = { expert_id: string } | { status: 'IN_REVIEW' | 'CLOSED' } | { response: string };
export interface Remote<T> { data: T | null; error: string; busy: boolean; refresh: () => void }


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
export interface FollowUpAnswer {
  question_id: string;
  choices?: string[];
  text?: string;
}
export interface FollowUpQuestion {
  id: string;
  prompt: string;
  kind: 'single' | 'multiple' | 'text';
  options: { id: string; label: string }[];
}
export interface Answer {
  answer: string;
  language: AnswerLanguage;
  outcome: 'answer' | 'caveat' | 'clarify' | 'escalate' | 'reject';
  evidence: Evidence[];
  confidence?: number;
  escalation?: { ticket_id?: string | null; ticket_status?: TicketStatus | null; message?: string | null } | null;
  safety_decisions?: { code: string; reason: string }[];
  photo?: {
    status?: string;
    crop?: string | null;
    failure_category?: string | null;
    follow_up_answers?: FollowUpAnswer[];
    vision?: { detail_quality?: 'clear' | 'limited' | 'insufficient' | null; limitations?: string[]; observations?: {
      part: string; symptom: string; severity?: string | null;
      affected_areas?: number | null; distribution?: string | null;
    }[] } | null;
  } | null;
  photo_advisory?: {
    crop: string;
    evidence_status: 'limited' | 'expert_review';
    follow_up_questions?: FollowUpQuestion[];
    evidence_gap?: 'unsupported_crop' | 'uncertain_photo' | 'no_matching_signs' |
      'no_applicable_source' | 'outside_guide_region' | 'retrieval_unavailable' | null;
    inspection_steps?: string[];
    comparison?: string | null;
    explanations: {
      title: string; source: Source; provenance: 'synthetic_training';
      matching_signs: string[]; unverified_signs: string[]; checks: string[];
      reported_signs?: string[];
      reported_absent_signs?: string[];
      category?: 'pest' | 'disease' | null;
      rationale?: string | null;
      publisher?: string | null;
      regions?: string[];
    }[];
  } | null;
}
export interface AudioPayload { data: string; encoding: 'base64'; media_type: 'audio/wav' }
export interface Speech {
  transcript: string; status?: 'recognized' | 'repeat' | 'clarify_language';
  language?: AnswerLanguage | null; message?: string | null;
}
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
  imageId?: string;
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


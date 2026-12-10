import { BASE_URL } from "@/lib/api";

export interface DraftCase {
  id: number;
  full_name: string | null;
  case_type: string | null;
  city: string | null;
  state: string | null;
}

export interface DraftTemplate {
  document_type: string;
  label: string;
  available: boolean;
  indexed: boolean;
  ready: boolean;
}

export interface DraftSummary {
  draft_id: number;
  case_id: number;
  document_type: string;
  title: string;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface SourceCitation {
  marker: string;
  document_title: string;
  act_name?: string | null;
  section_number?: string | null;
  source_file: string;
  page_map: Array<{
    pdf_page_number: number;
    printed_page_label?: string | null;
  }>;
}

export interface SavedDraft {
  draft_id: number;
  case_id: number;
  document_type: string;
  title?: string;
  content: string;
  citations: SourceCitation[];
  template_references?: Array<{
    document_title: string;
    source_file: string;
    page_map: Array<{ pdf_page_number: number }>;
  }>;
  created_at?: string;
  updated_at?: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}/api/module3${path}`, init);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail || `Module 3 request failed (${response.status})`);
  }
  return response.json();
}

export async function getDraftCases(): Promise<{ cases: DraftCase[] }> {
  return request("/cases");
}

export async function getDraftTemplates(): Promise<{
  templates: DraftTemplate[];
  storage_ready: boolean;
  setup_required: boolean;
  legal_authority_coverage: Record<string, string>;
}> {
  return request("/templates");
}

export async function getCaseDrafts(
  caseId: number,
): Promise<{ drafts: DraftSummary[] }> {
  return request(`/cases/${caseId}/drafts`);
}

export async function getCasePrefill(
  caseId: number,
): Promise<{ case_id: number; fields: Record<string, unknown> }> {
  return request(`/cases/${caseId}/prefill`);
}

export async function generateDraft(input: {
  case_id: number;
  document_type: string;
  overrides: Record<string, string>;
  consent_to_external_processing: boolean;
}): Promise<SavedDraft> {
  return request("/drafts/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export async function saveDraft(
  draftId: number,
  content: string,
): Promise<SavedDraft> {
  return request(`/drafts/${draftId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
  });
}

export async function getDraft(draftId: number): Promise<SavedDraft> {
  return request(`/drafts/${draftId}`);
}

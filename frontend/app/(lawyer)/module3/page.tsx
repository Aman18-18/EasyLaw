"use client";

import { useEffect, useState } from "react";
import {
  DraftCase,
  DraftSummary,
  DraftTemplate,
  SavedDraft,
  generateDraft,
  getDraft,
  getCaseDrafts,
  getCasePrefill,
  getDraftCases,
  getDraftTemplates,
  saveDraft,
} from "@/lib/module3";

const EDITABLE_FIELDS = [
  ["client_name", "Client name"],
  ["client_address", "Client address"],
  ["city", "City"],
  ["state", "State"],
  ["pin_code", "PIN code"],
  ["phone", "Phone"],
  ["email", "Email"],
  ["date_of_birth", "Date of birth"],
  ["aadhar_last4", "Aadhaar (last four only)"],
  ["case_type", "Case type"],
  ["incident_date", "Incident date"],
  ["opposing_party", "Opposing party"],
  ["claim_amount", "Claim amount"],
  ["court_preference", "Court preference"],
  ["fir_number", "FIR number"],
  ["fir_date", "FIR date"],
  ["police_station", "Police station"],
] as const;

function displayValue(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  return JSON.stringify(value, null, 2);
}

export default function Module3Page() {
  const [cases, setCases] = useState<DraftCase[]>([]);
  const [templates, setTemplates] = useState<DraftTemplate[]>([]);
  const [templateStorageReady, setTemplateStorageReady] = useState(false);
  const [caseId, setCaseId] = useState("");
  const [documentType, setDocumentType] = useState("");
  const [fields, setFields] = useState<Record<string, unknown>>({});
  const [overrides, setOverrides] = useState<Record<string, string>>({});
  const [savedDrafts, setSavedDrafts] = useState<DraftSummary[]>([]);
  const [caseDescription, setCaseDescription] = useState("");
  const [consent, setConsent] = useState(false);
  const [draft, setDraft] = useState<SavedDraft | null>(null);
  const [savedContent, setSavedContent] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [caseDataLoading, setCaseDataLoading] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    Promise.allSettled([getDraftCases(), getDraftTemplates()])
      .then(([caseResult, templateResult]) => {
        if (caseResult.status === "fulfilled") {
          setCases(caseResult.value.cases);
        } else {
          setError(caseResult.reason instanceof Error ? caseResult.reason.message : "Unable to load cases.");
        }
        if (templateResult.status === "fulfilled") {
          const result = templateResult.value;
          setTemplates(result.templates);
          setTemplateStorageReady(result.storage_ready);
          const defaultTemplate = result.templates.find(
            (item) => item.document_type === "rental_agreement" && item.ready,
          ) ?? result.templates.find((item) => item.ready);
          if (defaultTemplate) setDocumentType(defaultTemplate.document_type);
        } else {
          setError((current) => current ?? (templateResult.reason instanceof Error
            ? templateResult.reason.message
            : "Unable to load document templates."));
        }
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!caseId) return;
    let active = true;
    Promise.allSettled([
      getCasePrefill(Number(caseId)),
      getCaseDrafts(Number(caseId)),
    ])
      .then(([prefillResult, draftsResult]) => {
        if (!active) return;
        if (prefillResult.status === "fulfilled") {
          setFields(prefillResult.value.fields);
          setCaseDescription(displayValue(prefillResult.value.fields.case_description));
          setOverrides({});
        } else {
          setError(prefillResult.reason instanceof Error ? prefillResult.reason.message : "Unable to load case data.");
        }
        if (draftsResult.status === "fulfilled") {
          setSavedDrafts(draftsResult.value.drafts);
        } else {
          setError((current) => current ?? (draftsResult.reason instanceof Error
            ? draftsResult.reason.message
            : "Unable to load saved drafts."));
        }
      })
      .finally(() => {
        if (active) setCaseDataLoading(false);
      });
    return () => {
      active = false;
    };
  }, [caseId]);

  const hasUnsavedEdits = Boolean(draft && draft.content !== savedContent);

  const updateField = (key: string, value: string) => {
    setOverrides((current) => ({ ...current, [key]: value }));
    setConsent(false);
  };

  async function onGenerate() {
    if (!caseId || !documentType || !consent || caseDataLoading) return;
    setWorking(true);
    setError(null);
    setNotice(null);
    try {
      const generated = await generateDraft({
        case_id: Number(caseId),
        document_type: documentType,
        overrides: {
          ...overrides,
          case_description: caseDescription,
        },
        consent_to_external_processing: consent,
      });
      setDraft(generated);
      setSavedContent(generated.content);
      setSavedDrafts((current) => [
        {
          draft_id: generated.draft_id,
          case_id: generated.case_id,
          document_type: generated.document_type,
          title: generated.title ?? `${generated.document_type.replaceAll("_", " ")} draft`,
          created_at: generated.created_at,
          updated_at: generated.updated_at,
        },
        ...current.filter((item) => item.draft_id !== generated.draft_id),
      ]);
      setNotice("Draft created and saved to this case.");
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Draft generation failed.");
    } finally {
      setWorking(false);
    }
  }

  async function onSaveEdits() {
    if (!draft) return;
    setWorking(true);
    setError(null);
    try {
      const saved = await saveDraft(draft.draft_id, draft.content);
      setDraft(saved);
      setSavedContent(saved.content);
      setSavedDrafts((current) => current.map((item) => item.draft_id === saved.draft_id
        ? { ...item, title: saved.title ?? item.title, updated_at: saved.updated_at }
        : item));
      setNotice("Draft edits saved.");
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Unable to save draft edits.");
    } finally {
      setWorking(false);
    }
  }

  async function onLoadSavedDraft(draftId: number) {
    if (!draftId) return;
    if (hasUnsavedEdits && !window.confirm("Discard unsaved draft edits and open another draft?")) return;
    setWorking(true);
    setError(null);
    setNotice(null);
    try {
      const saved = await getDraft(draftId);
      setDraft(saved);
      setSavedContent(saved.content);
      setDocumentType(saved.document_type);
      setConsent(false);
    } catch (cause: unknown) {
      setError(cause instanceof Error ? cause.message : "Unable to open the saved draft.");
    } finally {
      setWorking(false);
    }
  }

  const selectedCase = cases.find((item) => String(item.id) === caseId);

  const uniqueTemplateRefs = draft?.template_references
    ? Array.from(
        draft.template_references.reduce<
          Map<string, { document_title: string; source_file: string; pages: number[] }>
        >((map, ref) => {
          const key = `${ref.document_title}::${ref.source_file}`;
          const existing = map.get(key) || {
            document_title: ref.document_title,
            source_file: ref.source_file,
            pages: [],
          };
          for (const page of ref.page_map || []) {
            if (
              typeof page.pdf_page_number === "number" &&
              !existing.pages.includes(page.pdf_page_number)
            ) {
              existing.pages.push(page.pdf_page_number);
            }
          }
          map.set(key, existing);
          return map;
        }, new Map()).values(),
      )
    : [];

  const handleCopyDraft = async () => {
    if (!draft?.content) return;
    await navigator.clipboard.writeText(draft.content);
    setNotice("Draft copied to clipboard.");
  };

  const handleDownloadDraft = () => {
    if (!draft?.content) return;
    const blob = new Blob([draft.content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(draft.title || "legal_draft").replace(/[^a-z0-9]+/gi, "_").toLowerCase()}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="min-h-screen bg-[#f5f5f0] font-sans text-[#1a1a1a]">
      <header className="border-b border-[#e0e0d8] bg-white/60 px-8 py-6">
        <p className="text-xs font-medium uppercase tracking-[0.18em] text-[#888]">Module 03</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-[#1a1a1a]">Document Drafting</h1>
        <p className="mt-1 text-sm text-[#666]">
          Prefill from a case, review the details, and create an editable first draft.
        </p>
      </header>

      <main className="mx-auto max-w-[1440px] px-8 py-6">
        <div className="mb-6 rounded-lg border border-[#e0e0d8] bg-white px-4 py-3 text-xs leading-5 text-[#666]">
          <span className="font-semibold text-[#1a1a1a]">Note:</span> Draft generation sends selected case details to Groq. Templates are structural references, not legal authorities. Legal-authority RAG citations are currently indexed for rental agreements.
        </div>

        {error && (
          <div role="alert" className="mb-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}
        {notice && (
          <div role="status" className="mb-4 rounded-md border border-green-200 bg-green-50 p-3 text-sm text-green-800">
            {notice}
          </div>
        )}

        {!loading && !templateStorageReady && (
          <div role="status" className="mb-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
            Module 3 storage is not ready. Check the database connection; if the schema is missing, apply{" "}
            <code>backend/migrations/001_module3_rag.sql</code>{" "}and run{" "}
            <code>backend/scripts/ingest_module3_rag.py</code>{" "}from the setup instructions.
          </div>
        )}

        {!loading && templateStorageReady && templates.some((item) => item.available && !item.ready) && (
          <div role="status" className="mb-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
            Some templates have not been indexed yet. Run the Module 3 ingestion command before using them.
          </div>
        )}

        {loading ? (
          <p className="text-sm text-[#777]">Loading cases and templates...</p>
        ) : (
          <div className="grid gap-6 xl:grid-cols-[minmax(340px,0.8fr)_minmax(0,1.2fr)]">
            <section className="space-y-5">
              <div className="rounded-md border border-[#e0e0d8] bg-white p-5">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-[#444]">
                  Draft setup
                </h2>
                <label className="mt-4 block text-xs font-medium text-[#666]">
                  Case
                  <select
                    value={caseId}
                    disabled={working || loading}
                    onChange={(event) => {
                      if (hasUnsavedEdits && !window.confirm("Discard unsaved draft edits and switch cases?")) return;
                      const nextCaseId = event.target.value;
                      setCaseId(nextCaseId);
                      setCaseDataLoading(Boolean(nextCaseId));
                      setFields({});
                      setOverrides({});
                      setCaseDescription("");
                      setSavedDrafts([]);
                      setDraft(null);
                      setSavedContent(null);
                      setConsent(false);
                      setError(null);
                      setNotice(null);
                    }}
                    className="mt-1 w-full rounded border border-[#d8d8d0] bg-white px-3 py-2 text-sm text-[#222]"
                  >
                    <option value="">Select a Module 1 case</option>
                    {cases.map((item) => (
                      <option key={item.id} value={item.id}>
                        #{item.id} — {item.full_name || "Unnamed client"} — {item.case_type || "Unspecified"}
                      </option>
                    ))}
                  </select>
                </label>
                {!loading && cases.length === 0 && (
                  <p className="mt-2 text-xs text-[#888]">No cases are available yet. Create a case in Module 1 first.</p>
                )}

                <label className="mt-4 block text-xs font-medium text-[#666]">
                  Document template
                  <select
                    value={documentType}
                    disabled={working || !caseId || caseDataLoading}
                    onChange={(event) => {
                      if (hasUnsavedEdits && !window.confirm("Discard unsaved draft edits and change the template?")) return;
                      setDocumentType(event.target.value);
                      setDraft(null);
                      setSavedContent(null);
                      setConsent(false);
                    }}
                    className="mt-1 w-full rounded border border-[#d8d8d0] bg-white px-3 py-2 text-sm text-[#222]"
                  >
                    <option value="">Choose an indexed template</option>
                    {templates.filter((item) => item.available).map((item) => (
                      <option key={item.document_type} value={item.document_type} disabled={!item.ready}>
                        {item.label}{item.ready ? "" : " (indexing required)"}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="mt-4 block text-xs font-medium text-[#666]">
                  Saved drafts for this case
                  <select
                    value={draft?.case_id === Number(caseId) ? String(draft.draft_id) : ""}
                    onChange={(event) => void onLoadSavedDraft(Number(event.target.value))}
                    disabled={!caseId || caseDataLoading || working || savedDrafts.length === 0}
                    className="mt-1 w-full rounded border border-[#d8d8d0] bg-white px-3 py-2 text-sm text-[#222] disabled:bg-[#f4f4f0]"
                  >
                    <option value="">{caseDataLoading ? "Loading saved drafts..." : savedDrafts.length ? "Select a saved draft" : "No saved drafts for this case"}</option>
                    {savedDrafts.map((item) => (
                      <option key={item.draft_id} value={item.draft_id}>
                        {item.title} · #{item.draft_id}
                      </option>
                    ))}
                  </select>
                </label>

                {selectedCase && (
                  <p className="mt-3 text-xs text-[#777]">
                    Selected case: #{selectedCase.id}, {selectedCase.city}, {selectedCase.state}
                  </p>
                )}
              </div>

              <div className="rounded-md border border-[#e0e0d8] bg-white p-5">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-[#444]">
                  Prefilled fields
                </h2>
                <p className="mt-1 text-xs text-[#888]">
                  Values come from intake. Blank values remain placeholders unless supplied here.
                </p>
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  {EDITABLE_FIELDS.map(([key, label]) => (
                    <label key={key} className="block text-xs font-medium text-[#666]">
                      {label}
                      <input
                        disabled={!caseId || caseDataLoading || working}
                        value={
                          overrides[key] ??
                          displayValue(fields[key])
                        }
                        onChange={(event) => updateField(key, event.target.value)}
                        className="mt-1 w-full rounded border border-[#d8d8d0] px-3 py-2 text-sm text-[#222]"
                      />
                    </label>
                  ))}
                </div>
                <label className="mt-3 block text-xs font-medium text-[#666]">
                  Case description / additional drafting context
                  <textarea
                    rows={5}
                    disabled={!caseId || caseDataLoading || working}
                    value={overrides.case_description ?? caseDescription}
                    onChange={(event) => {
                      setCaseDescription(event.target.value);
                      updateField("case_description", event.target.value);
                    }}
                    className="mt-1 w-full rounded border border-[#d8d8d0] px-3 py-2 text-sm text-[#222]"
                  />
                </label>
              </div>

              <div className="rounded-md border border-[#e0e0d8] bg-white p-5">
                <label className="flex items-start gap-2 text-sm text-[#555]">
                  <input
                    type="checkbox"
                    checked={consent}
                    disabled={!caseId || !documentType || working || caseDataLoading}
                    onChange={(event) => setConsent(event.target.checked)}
                    className="mt-1"
                  />
                  <span>
                    I understand the selected case details and drafting context will be sent to the
                    configured Groq service. Changing these details resets my consent.
                  </span>
                </label>
                <button
                  type="button"
                  onClick={onGenerate}
                  disabled={!caseId || !documentType || !consent || working || caseDataLoading}
                  className="mt-4 w-full rounded bg-[#171717] px-4 py-3 text-sm font-medium text-white transition-colors hover:bg-[#333] disabled:cursor-not-allowed disabled:bg-[#aaa]"
                >
                  {working ? "Working..." : "Generate draft"}
                </button>
              </div>
            </section>

            <section className="min-w-0 rounded-xl border border-[#e0e0d8] bg-white p-6">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e0e0d8] pb-4">
                <div>
                  <h2 className="text-sm font-semibold uppercase tracking-wide text-[#444]">
                    Editable draft
                  </h2>
                  <p className="mt-0.5 text-xs text-[#888]">
                    {draft
                      ? `Saved draft #${draft.draft_id}${hasUnsavedEdits ? " · Unsaved edits" : " · All edits saved"}`
                      : "Generated content will appear here."}
                  </p>
                </div>
                {draft && (
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={handleCopyDraft}
                      className="rounded-md border border-[#e0e0d8] bg-white px-3 py-1.5 text-xs font-medium text-[#333] transition-colors hover:bg-[#f5f5f0]"
                    >
                      Copy
                    </button>
                    <button
                      type="button"
                      onClick={handleDownloadDraft}
                      className="rounded-md border border-[#e0e0d8] bg-white px-3 py-1.5 text-xs font-medium text-[#333] transition-colors hover:bg-[#f5f5f0]"
                    >
                      Download .txt
                    </button>
                    <button
                      type="button"
                      onClick={onSaveEdits}
                      disabled={working || !hasUnsavedEdits || !draft?.content.trim()}
                      className="rounded-md bg-[#1a1a1a] px-3.5 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#333] disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      Save edits
                    </button>
                  </div>
                )}
              </div>
              <textarea
                aria-label="Editable legal document draft"
                disabled={working || !draft}
                maxLength={100000}
                value={draft?.content ?? ""}
                onChange={(event) =>
                  setDraft((current) =>
                    current ? { ...current, content: event.target.value } : current,
                  )
                }
                placeholder="Select a case and template, then generate a draft."
                className="mt-4 min-h-[540px] w-full resize-y rounded-lg border border-[#e0e0d8] bg-[#fafaf7] p-5 font-sans text-sm leading-7 text-[#1a1a1a] focus:border-[#1a1a1a] focus:outline-none"
              />

              {draft && (
                <div className="mt-6 grid gap-5 border-t border-[#e0e0d8] pt-5 lg:grid-cols-2">
                  <div className="min-w-0">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-[#555]">
                      Legal citations
                    </h3>
                    {draft.citations.length ? (
                      <ul className="mt-2.5 space-y-2.5">
                        {draft.citations.map((citation) => (
                          <li
                            key={`${citation.marker}-${citation.source_file}-${citation.section_number}`}
                            className="min-w-0 break-words rounded-lg border border-[#e6e6df] bg-[#fafaf8] p-3.5 text-xs text-[#555]"
                          >
                            <div className="font-semibold text-[#1a1a1a]">
                              {citation.marker} {citation.document_title}
                              {citation.section_number && (
                                <span className="font-normal text-[#555]"> — Section {citation.section_number}</span>
                              )}
                            </div>
                            <div className="mt-1 break-all text-[#777]">
                              {citation.source_file.split("/").pop()}
                            </div>
                            <div className="mt-1 text-[#666]">
                              PDF page(s):{" "}
                              {citation.page_map.map((page) => page.pdf_page_number).join(", ") || "Not identified"}
                            </div>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-2.5 rounded-lg border border-dashed border-[#e0e0d8] bg-[#fafaf8] p-3.5 text-xs text-[#777]">
                        No legal-authority citations were retrieved for this draft. Review all legal
                        points with counsel.
                      </p>
                    )}
                  </div>
                  <div className="min-w-0">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-[#555]">
                      Template references (not authorities)
                    </h3>
                    <ul className="mt-2.5 space-y-2.5">
                      {uniqueTemplateRefs.map((reference) => (
                        <li
                          key={`${reference.document_title}-${reference.source_file}`}
                          className="min-w-0 break-words rounded-lg border border-[#e6e6df] bg-[#fafaf8] p-3.5 text-xs text-[#555]"
                        >
                          <div className="font-semibold text-[#1a1a1a]">{reference.document_title}</div>
                          <div className="mt-1 break-all text-[#777]">
                            {reference.source_file.split("/").pop()}
                          </div>
                          {reference.pages.length > 0 && (
                            <div className="mt-1 text-[#666]">
                              Template page(s): {reference.pages.sort((a, b) => a - b).join(", ")}
                            </div>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  );
}

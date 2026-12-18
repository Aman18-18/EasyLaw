"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  getAllCases,
  createDraft,
  getAllDrafts,
  updateDraft,
  deleteDraft,
  getWebSocketUrl,
} from "@/lib/api";

interface CaseItem {
  id: number;
  full_name: string;
  case_type: string;
  city: string;
  state: string;
  opposing_party?: string;
}

interface DraftItem {
  id: number;
  case_id: number;
  template_type: string;
  title: string;
  instructions?: string;
  content: string;
  created_at: string;
  client_name?: string;
  case_name?: string;
  case_type?: string;
}

const TEMPLATES = [
  { id: "legal_notice", label: "Legal Notice", desc: "Formal pre-litigation demand or warning notice" },
  { id: "cheque_bounce_notice", label: "Sec 138 NI Act Notice", desc: "Statutory 15-day demand notice for dishonoured cheque" },
  { id: "civil_plaint", label: "Civil Plaint / Petition", desc: "Original suit plaint under CPC for civil court filing" },
  { id: "written_statement", label: "Written Statement", desc: "Defendant's formal reply & parawise denial" },
  { id: "bail_application", label: "Regular Bail Application", desc: "Bail petition under Sec 437/439 CrPC / BNSS" },
  { id: "anticipatory_bail", label: "Anticipatory Bail", desc: "Pre-arrest bail application under Sec 438 CrPC / BNSS" },
  { id: "affidavit", label: "Sworn Affidavit", desc: "Notarised statement of facts on oath" },
  { id: "consumer_complaint", label: "Consumer Complaint", desc: "Complaint before District/State Consumer Commission" },
  { id: "writ_petition", label: "Writ Petition (Art. 226)", desc: "High Court constitutional writ petition" },
  { id: "reply_to_notice", label: "Reply to Legal Notice", desc: "Formal advocate reply refuting allegations" },
  { id: "vakalatnama_brief", label: "Case Brief & Synopsis", desc: "Structured list of dates, events & legal grounds" },
];

export default function Module3DraftingPage() {
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [drafts, setDrafts] = useState<DraftItem[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<number | "">("");
  const [templateType, setTemplateType] = useState<string>("legal_notice");
  const [instructions, setInstructions] = useState<string>("");

  const [activeDraft, setActiveDraft] = useState<DraftItem | null>(null);
  const [editedTitle, setEditedTitle] = useState<string>("");
  const [editedContent, setEditedContent] = useState<string>("");

  const [loading, setLoading] = useState<boolean>(true);
  const [generating, setGenerating] = useState<boolean>(false);
  const [saving, setSaving] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [copied, setCopied] = useState<boolean>(false);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      const [casesRes, draftsRes] = await Promise.all([getAllCases(), getAllDrafts()]);
      const loadedCases: CaseItem[] = casesRes.cases || [];
      const loadedDrafts: DraftItem[] = draftsRes.drafts || [];
      setCases(loadedCases);
      setDrafts(loadedDrafts);

      if (loadedCases.length > 0 && selectedCaseId === "") {
        setSelectedCaseId(loadedCases[0].id);
      }
      if (loadedDrafts.length > 0 && !activeDraft) {
        setActiveDraft(loadedDrafts[0]);
        setEditedTitle(loadedDrafts[0].title);
        setEditedContent(loadedDrafts[0].content);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load data");
    } finally {
      setLoading(false);
    }
  }, [selectedCaseId, activeDraft]);

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Real-time WebSocket updates for NEW_DRAFT / NEW_CASE
  useEffect(() => {
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(getWebSocketUrl("/ws/dashboard"));
      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload.event === "NEW_DRAFT" || payload.event === "NEW_CASE") {
            loadData();
          }
        } catch {
          // ignore malformed messages
        }
      };
    } catch {
      // ignore ws connection errors
    }
    return () => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, [loadData]);

  const handleSelectDraft = (draft: DraftItem) => {
    setActiveDraft(draft);
    setEditedTitle(draft.title);
    setEditedContent(draft.content);
    setStatusMsg(null);
    setError(null);
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCaseId) {
      setError("Please select a client case first.");
      return;
    }
    setError(null);
    setStatusMsg(null);
    setGenerating(true);

    try {
      const res = await createDraft(Number(selectedCaseId), templateType, instructions.trim());
      const newDraft: DraftItem = res.draft;
      setDrafts((prev) => [newDraft, ...prev]);
      setActiveDraft(newDraft);
      setEditedTitle(newDraft.title);
      setEditedContent(newDraft.content);
      setStatusMsg("Draft generated and saved.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to generate draft");
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveEdits = async () => {
    if (!activeDraft) return;
    setSaving(true);
    setError(null);
    setStatusMsg(null);
    try {
      await updateDraft(activeDraft.id, editedContent, editedTitle);
      setDrafts((prev) =>
        prev.map((d) =>
          d.id === activeDraft.id ? { ...d, title: editedTitle, content: editedContent } : d
        )
      );
      setActiveDraft({ ...activeDraft, title: editedTitle, content: editedContent });
      setStatusMsg("Changes saved to database.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save changes");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (draftId: number) => {
    try {
      await deleteDraft(draftId);
      const remaining = drafts.filter((d) => d.id !== draftId);
      setDrafts(remaining);
      if (activeDraft?.id === draftId) {
        const next = remaining[0] || null;
        setActiveDraft(next);
        setEditedTitle(next?.title || "");
        setEditedContent(next?.content || "");
      }
      setStatusMsg("Draft deleted.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete draft");
    }
  };

  const handleCopy = async () => {
    if (!editedContent) return;
    await navigator.clipboard.writeText(editedContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadTxt = () => {
    if (!editedContent) return;
    const blob = new Blob([editedContent], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(editedTitle || "legal_draft").replace(/[^a-z0-9]+/gi, "_").toLowerCase()}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="min-h-screen bg-[#f5f5f0] text-[#1a1a1a] p-6 md:p-8">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-2 border-b border-[#e0e0d8] pb-4">
          <div>
            <p className="text-xs uppercase tracking-widest text-[#888]">Module 03</p>
            <h1 className="text-2xl font-semibold tracking-tight">AI Document Drafting</h1>
            <p className="text-sm text-[#444] mt-1">
              Generate court-ready Indian legal drafts from case intake records and meeting notes.
            </p>
          </div>
          <div className="text-xs text-[#888]">
            {drafts.length} {drafts.length === 1 ? "draft" : "drafts"} saved
          </div>
        </div>

        {/* Alerts */}
        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-lg text-sm">
            {statusMsg}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Column: Generator Form + Draft History */}
          <div className="lg:col-span-4 space-y-6">
            <form
              onSubmit={handleGenerate}
              className="bg-white border border-[#e0e0d8] rounded-xl p-5 space-y-4"
            >
              <h2 className="text-sm font-semibold uppercase tracking-wider text-[#444]">
                New Draft
              </h2>

              {/* Case Selector */}
              <div>
                <label className="block text-xs font-medium text-[#444] mb-1.5">
                  Select Client Case
                </label>
                <select
                  value={selectedCaseId}
                  onChange={(e) => setSelectedCaseId(e.target.value ? Number(e.target.value) : "")}
                  className="w-full bg-[#f5f5f0] border border-[#e0e0d8] rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-[#1a1a1a]"
                  disabled={loading || cases.length === 0}
                >
                  {cases.length === 0 ? (
                    <option value="">No cases found — add one in Module 1</option>
                  ) : (
                    cases.map((c) => (
                      <option key={c.id} value={c.id}>
                        #{c.id} — {c.full_name} ({c.case_type})
                      </option>
                    ))
                  )}
                </select>
              </div>

              {/* Template Selector */}
              <div>
                <label className="block text-xs font-medium text-[#444] mb-1.5">
                  Document Template
                </label>
                <select
                  value={templateType}
                  onChange={(e) => setTemplateType(e.target.value)}
                  className="w-full bg-[#f5f5f0] border border-[#e0e0d8] rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-[#1a1a1a]"
                >
                  {TEMPLATES.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.label}
                    </option>
                  ))}
                </select>
                <p className="text-xs text-[#888] mt-1">
                  {TEMPLATES.find((t) => t.id === templateType)?.desc}
                </p>
              </div>

              {/* Custom Instructions */}
              <div>
                <label className="block text-xs font-medium text-[#444] mb-1.5">
                  Advocate Instructions (Optional)
                </label>
                <textarea
                  rows={4}
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                  placeholder="e.g., Emphasize limitation period, include Section 420 IPC / 318 BNS, seek interim injunction..."
                  className="w-full bg-[#f5f5f0] border border-[#e0e0d8] rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-[#1a1a1a] resize-none"
                />
              </div>

              <button
                type="submit"
                disabled={generating || !selectedCaseId}
                className="w-full bg-[#1a1a1a] text-white hover:bg-[#333] disabled:opacity-50 disabled:cursor-not-allowed py-2.5 px-4 rounded-lg text-sm font-medium transition-colors"
              >
                {generating ? "Drafting with AI..." : "Generate Draft with AI"}
              </button>
            </form>

            {/* Saved Drafts List */}
            <div className="bg-white border border-[#e0e0d8] rounded-xl p-5 space-y-3">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-[#444]">
                Saved Drafts
              </h2>

              {loading ? (
                <p className="text-xs text-[#888]">Loading drafts...</p>
              ) : drafts.length === 0 ? (
                <p className="text-xs text-[#888]">
                  No drafts yet. Select a case and generate your first legal document.
                </p>
              ) : (
                <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                  {drafts.map((d) => {
                    const isSelected = activeDraft?.id === d.id;
                    return (
                      <div
                        key={d.id}
                        onClick={() => handleSelectDraft(d)}
                        className={`p-3 rounded-lg border cursor-pointer transition-colors ${
                          isSelected
                            ? "bg-[#f5f5f0] border-[#1a1a1a]"
                            : "bg-white border-[#e0e0d8] hover:bg-[#fafaf7]"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <p className="text-sm font-medium text-[#1a1a1a] line-clamp-1">
                            {d.title}
                          </p>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleDelete(d.id);
                            }}
                            className="text-xs text-[#888] hover:text-red-600 px-1"
                            title="Delete draft"
                          >
                            ✕
                          </button>
                        </div>
                        <p className="text-xs text-[#888] mt-1">
                          {d.client_name || d.case_name || `Case #${d.case_id}`} •{" "}
                          {d.template_type.replace(/_/g, " ")}
                        </p>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {/* Right Column: Editable Document Workspace */}
          <div className="lg:col-span-8">
            <div className="bg-white border border-[#e0e0d8] rounded-xl p-6 min-h-[640px] flex flex-col">
              {activeDraft ? (
                <>
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#e0e0d8] pb-4 mb-4">
                    <input
                      type="text"
                      value={editedTitle}
                      onChange={(e) => setEditedTitle(e.target.value)}
                      className="text-lg font-semibold text-[#1a1a1a] bg-transparent border-b border-transparent focus:border-[#1a1a1a] focus:outline-none flex-1"
                    />
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <button
                        type="button"
                        onClick={handleCopy}
                        className="px-3 py-1.5 text-xs border border-[#e0e0d8] rounded-md hover:bg-[#f5f5f0] transition-colors"
                      >
                        {copied ? "Copied!" : "Copy"}
                      </button>
                      <button
                        type="button"
                        onClick={handleDownloadTxt}
                        className="px-3 py-1.5 text-xs border border-[#e0e0d8] rounded-md hover:bg-[#f5f5f0] transition-colors"
                      >
                        Download .txt
                      </button>
                      <button
                        type="button"
                        onClick={handleSaveEdits}
                        disabled={saving}
                        className="px-3.5 py-1.5 text-xs bg-[#1a1a1a] text-white rounded-md hover:bg-[#333] disabled:opacity-50 transition-colors"
                      >
                        {saving ? "Saving..." : "Save Edits"}
                      </button>
                    </div>
                  </div>

                  <textarea
                    value={editedContent}
                    onChange={(e) => setEditedContent(e.target.value)}
                    className="flex-1 w-full font-serif text-sm leading-relaxed text-[#1a1a1a] bg-[#fafaf7] border border-[#e0e0d8] rounded-lg p-5 focus:outline-none focus:border-[#1a1a1a] resize-none min-h-[540px]"
                  />
                </>
              ) : (
                <div className="flex-1 flex flex-col items-center justify-center text-center text-[#888] p-8">
                  <p className="text-base font-medium text-[#444]">No draft selected</p>
                  <p className="text-sm mt-1 max-w-md">
                    Choose a client case and document template on the left, then click{" "}
                    <span className="font-medium text-[#1a1a1a]">Generate Draft with AI</span>.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

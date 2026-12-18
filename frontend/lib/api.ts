export const BASE_URL =
  process.env.NEXT_PUBLIC_BACKEND_URL || "https://easylaw-lula.onrender.com";

export function getWebSocketUrl(path = "/ws/dashboard"): string {
  if (process.env.NEXT_PUBLIC_WS_URL) {
    return `${process.env.NEXT_PUBLIC_WS_URL}${path}`;
  }
  const isHttps = BASE_URL.startsWith("https://");
  const wsProto = isHttps ? "wss://" : "ws://";
  const host = BASE_URL.replace(/^https?:\/\//, "");
  return `${wsProto}${host}${path}`;
}

export async function submitIntakeForm(formData: Record<string, unknown>) {
  const res = await fetch(`${BASE_URL}/api/module1/intake`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(formData),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Intake submission failed" }));
    throw new Error(error.detail || "Intake submission failed");
  }
  return res.json();
}

export async function getAllCases() {
  const res = await fetch(`${BASE_URL}/api/module1/cases`);
  if (!res.ok) {
    throw new Error("Failed to fetch cases");
  }
  return res.json();
}

// ─── Module 2 — Meeting Notetaker ───────────────────────────────────

export async function uploadMeetingAudio(file: File, caseId: number) {
  const formData = new FormData();
  formData.append("audio", file);
  formData.append("case_id", caseId.toString());

  const res = await fetch(`${BASE_URL}/api/module2/notetaker/upload`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Upload failed" }));
    throw new Error(error.detail || "Upload failed");
  }

  return res.json();
}

export async function getMeetingNotes(caseId: number) {
  const res = await fetch(`${BASE_URL}/api/module2/notetaker/notes/${caseId}`);
  if (!res.ok) {
    throw new Error("Failed to fetch meeting notes");
  }
  return res.json();
}

export async function getAllMeetingNotes() {
  const res = await fetch(`${BASE_URL}/api/module2/notetaker/all`);
  if (!res.ok) {
    throw new Error("Failed to fetch all meeting notes");
  }
  return res.json();
}

export async function getSingleNote(noteId: number) {
  const res = await fetch(`${BASE_URL}/api/module2/notetaker/note/${noteId}`);
  if (!res.ok) {
    throw new Error("Failed to fetch note details");
  }
  return res.json();
}

// ─── Module 3 — Document Drafting ───────────────────────────────────

export async function createDraft(
  caseId: number,
  templateType: string,
  instructions?: string
) {
  const res = await fetch(`${BASE_URL}/api/module3/draft`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      case_id: caseId,
      template_type: templateType,
      instructions: instructions || undefined,
    }),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Draft generation failed" }));
    throw new Error(error.detail || "Draft generation failed");
  }
  return res.json();
}

export async function getAllDrafts() {
  const res = await fetch(`${BASE_URL}/api/module3/drafts`);
  if (!res.ok) {
    throw new Error("Failed to fetch drafts");
  }
  return res.json();
}

export async function getDraftsByCase(caseId: number) {
  const res = await fetch(`${BASE_URL}/api/module3/drafts/${caseId}`);
  if (!res.ok) {
    throw new Error("Failed to fetch case drafts");
  }
  return res.json();
}

export async function getSingleDraft(draftId: number) {
  const res = await fetch(`${BASE_URL}/api/module3/draft/${draftId}`);
  if (!res.ok) {
    throw new Error("Failed to fetch draft");
  }
  return res.json();
}

export async function updateDraft(draftId: number, content: string, title?: string) {
  const res = await fetch(`${BASE_URL}/api/module3/draft/${draftId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content, title }),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Failed to save draft" }));
    throw new Error(error.detail || "Failed to save draft");
  }
  return res.json();
}

export async function deleteDraft(draftId: number) {
  const res = await fetch(`${BASE_URL}/api/module3/draft/${draftId}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new Error("Failed to delete draft");
  }
  return res.json();
}
async function req<T = any>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(`/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`${r.status}: ${await r.text()}`);
  return r.json();
}

export const api = {
  health: () => req("/health"),
  cases: (status?: string) => req<any[]>(`/cases${status ? `?status=${status}` : ""}`),
  caseDetail: (id: string) => req(`/cases/${id}`),
  decide: (id: string, use_llm: boolean) => req(`/cases/${id}/decide`, { use_llm }),
  trace: (id: string) => req<{ trace: any; hash_valid: boolean }>(`/traces/${id}`),
  batch: (n: number) => req("/batch", { n }),
  timeMachine: (months: number) => req("/time-machine", { months }),
  learning: () => req("/learning"),
  reset: () => req("/reset", {}),
};

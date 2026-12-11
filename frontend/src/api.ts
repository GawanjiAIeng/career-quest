import type {
  AssistantReply, ChatTurn, DirectoryEntry, EmployeeView,
} from './types';

const BASE = '';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    headers: init?.body ? { 'content-type': 'application/json' } : undefined,
    ...init,
  });
  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`;
    try {
      const payload = await response.json();
      if (payload?.detail) {
        message = typeof payload.detail === 'string'
          ? payload.detail
          : payload.detail.error || JSON.stringify(payload.detail);
      }
    } catch { /* not json */ }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const api = {
  stats: () => request<any>('/api/stats'),
  model: () => request<any>('/api/model'),
  catalog: () => request<any>('/api/catalog'),
  employees: (search?: string) =>
    request<{ employees: DirectoryEntry[] }>(
      `/api/employees?limit=60${search ? `&search=${encodeURIComponent(search)}` : ''}`,
    ),
  view: (employeeId: string, target?: string | null) =>
    request<EmployeeView>(
      `/api/employees/${employeeId}${target ? `?target=${encodeURIComponent(target)}` : ''}`,
    ),
  role: (roleId: string) => request<any>(`/api/roles/${roleId}`),
  roles: () => request<any>('/api/roles'),
  setTarget: (employeeId: string, roleId: string) =>
    request<any>('/api/employees/target', {
      method: 'POST',
      body: JSON.stringify({ employee_id: employeeId, role_id: roleId }),
    }),
  complete: (employeeId: string, activityId: string) =>
    request<any>('/api/employees/complete', {
      method: 'POST',
      body: JSON.stringify({ employee_id: employeeId, activity_id: activityId }),
    }),
  reset: (employeeId: string) =>
    request<any>(`/api/employees/${employeeId}/reset`, { method: 'POST' }),
  ask: (employeeId: string, question: string, target: string | null, history: ChatTurn[]) =>
    request<AssistantReply>('/api/assistant/ask', {
      method: 'POST',
      body: JSON.stringify({
        employee_id: employeeId,
        question,
        target_role_id: target,
        history: history.map((t) => ({ role: t.role, content: t.content })),
      }),
    }),
  context: (employeeId: string, target?: string | null) =>
    request<{ context: string; mode: string; system_prompt: string }>(
      `/api/assistant/context/${employeeId}${target ? `?target=${encodeURIComponent(target)}` : ''}`,
    ),
};

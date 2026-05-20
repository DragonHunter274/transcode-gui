const base = '/api';

async function req(method, path, body) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(base + path, opts);
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(text || res.statusText);
  }
  return res.status === 204 ? null : res.json();
}

export const api = {
  files: (path) => req('GET', `/files${path ? '?path=' + encodeURIComponent(path) : ''}`),
  jobs: () => req('GET', '/jobs'),
  addJob: (source_path, vmaf_target) => req('POST', '/jobs', { source_path, vmaf_target }),
  removeJob: (id) => req('DELETE', `/jobs/${id}`),
  requeueJob: (id) => req('POST', `/jobs/${id}/requeue`),
  markDone: (id) => req('POST', `/jobs/${id}/mark-done`),
  keepTranscoded: (id) => req('POST', `/jobs/${id}/keep`),
  discardTranscoded: (id) => req('POST', `/jobs/${id}/discard`),
  videoUrl: (path) => `/api/video?path=${encodeURIComponent(path)}`,
};

export function fmtSize(bytes) {
  if (bytes == null) return '—';
  if (bytes >= 1e9) return (bytes / 1e9).toFixed(2) + ' GB';
  if (bytes >= 1e6) return (bytes / 1e6).toFixed(1) + ' MB';
  return (bytes / 1e3).toFixed(0) + ' KB';
}

export function fmtPct(n) {
  return n == null ? '—' : n.toFixed(1) + '%';
}

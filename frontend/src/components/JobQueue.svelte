<script>
  import { api, fmtSize, fmtPct } from '../lib/api.js';

  let { jobs, statuses, onCompare = null } = $props();

  let filtered = $derived(
    jobs
      .filter(j => statuses.includes(j.status))
      .sort((a, b) => {
        const order = { encoding: 0, crf_searching: 1, pending: 2, failed: 3, cancelled: 4, done: 5 };
        return (order[a.status] ?? 9) - (order[b.status] ?? 9) || a.id - b.id;
      })
  );

  async function remove(job) {
    try { await api.removeJob(job.id); } catch (e) { alert(e.message); }
  }

  async function requeue(job) {
    try { await api.requeueJob(job.id); } catch (e) { alert(e.message); }
  }

  async function markDone(job) {
    try { await api.markDone(job.id); } catch (e) { alert(e.message); }
  }

  async function keep(job) {
    if (!confirm('Replace original with the transcoded file?')) return;
    try { await api.keepTranscoded(job.id); } catch (e) { alert(e.message); }
  }

  async function discard(job) {
    if (!confirm('Delete the transcoded file?')) return;
    try { await api.discardTranscoded(job.id); } catch (e) { alert(e.message); }
  }

  function basename(path) {
    return path?.split('/').pop() ?? path;
  }

  function savings(job) {
    if (!job.source_size || !job.output_size) return null;
    const pct = ((job.source_size - job.output_size) / job.source_size * 100).toFixed(1);
    const saved = fmtSize(job.source_size - job.output_size);
    return { pct, saved, bigger: job.output_size > job.source_size };
  }
</script>

<div class="queue">
  {#if filtered.length === 0}
    <div class="empty">
      {statuses.includes('done') ? 'No completed jobs yet.' : 'Queue is empty.'}
    </div>
  {/if}

  {#each filtered as job (job.id)}
    {@const s = savings(job)}
    <div class="card" class:active={job.status === 'encoding' || job.status === 'crf_searching'}>
      <div class="card-header">
        <div class="file-info">
          <span class="filename" title={job.source_path}>{basename(job.source_path)}</span>
          <span class="path-hint" title={job.source_path}>{job.source_path}</span>
        </div>
        <div class="header-right">
          <span class="status-pill status-{job.status}">{job.status.replace('_', ' ')}</span>
          {#if job.crf != null}
            <span class="meta">CRF {job.crf}</span>
          {/if}
        </div>
      </div>

      <div class="sizes">
        <span>Source: <strong class="mono">{fmtSize(job.source_size)}</strong></span>
        {#if job.status === 'done'}
          <span>Output: <strong class="mono">{fmtSize(job.output_size)}</strong></span>
          {#if s}
            <span class:saving={!s.bigger} class:growing={s.bigger}>
              {s.bigger ? '+' : '-'}{s.pct}% ({s.saved})
            </span>
          {/if}
        {/if}
      </div>

      {#if job.status === 'encoding'}
        <div class="progress-wrap">
          <div class="progress-bar">
            <div class="progress-fill" style="width: {job.encoding_progress ?? 0}%"></div>
          </div>
          <span class="progress-label mono">{fmtPct(job.encoding_progress)}</span>
        </div>
      {/if}

      {#if job.status === 'crf_searching'}
        <div class="progress-wrap">
          <div class="progress-bar indeterminate"><div class="progress-fill-anim"></div></div>
          <span class="progress-label">Searching for best CRF…</span>
        </div>
      {/if}

      {#if job.log_tail && (job.status === 'crf_searching' || job.status === 'encoding' || job.status === 'failed')}
        <details class="log-details">
          <summary>Log</summary>
          <pre class="log">{job.log_tail}</pre>
        </details>
      {/if}

      {#if job.error_message}
        <div class="error-msg">{job.error_message}</div>
      {/if}

      <div class="actions">
        {#if job.status === 'done'}
          {#if onCompare}
            <button class="primary" onclick={() => onCompare(job)}>Compare</button>
          {/if}
          <button class="success" onclick={() => keep(job)}>Keep transcoded</button>
          <button class="danger" onclick={() => discard(job)}>Discard</button>
        {:else if job.status === 'failed' || job.status === 'cancelled'}
          <button class="success" onclick={() => markDone(job)}>Mark done</button>
          <button onclick={() => requeue(job)}>Retry</button>
          <button class="danger" onclick={() => remove(job)}>Remove</button>
        {:else if job.status === 'pending'}
          <button class="danger" onclick={() => remove(job)}>Remove</button>
        {/if}
      </div>
    </div>
  {/each}
</div>

<style>
  .queue { height: 100%; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; }

  .empty { text-align: center; color: var(--muted); padding: 60px 20px; }

  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .card.active { border-color: #1d4ed8; }

  .card-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
  .file-info { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
  .filename { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .path-hint { font-size: 11px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  .header-right { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
  .meta { font-size: 12px; color: var(--muted); }

  .sizes { display: flex; gap: 16px; flex-wrap: wrap; font-size: 13px; color: var(--muted); }
  .saving { color: var(--success); }
  .growing { color: var(--warn); }

  .progress-wrap { display: flex; align-items: center; gap: 10px; }
  .progress-bar { flex: 1; height: 8px; background: var(--surface2); border-radius: 4px; overflow: hidden; }
  .progress-fill { height: 100%; background: var(--accent); border-radius: 4px; transition: width 0.5s; }
  .progress-label { font-size: 12px; color: var(--muted); white-space: nowrap; }

  /* Indeterminate animation for CRF search */
  .indeterminate { position: relative; }
  .progress-fill-anim {
    position: absolute;
    height: 100%;
    width: 40%;
    background: var(--accent);
    border-radius: 4px;
    animation: slide 1.4s infinite ease-in-out;
  }
  @keyframes slide {
    0% { left: -40%; }
    100% { left: 100%; }
  }

  .log-details { font-size: 12px; }
  .log-details summary { cursor: pointer; color: var(--muted); user-select: none; }
  .log {
    margin-top: 6px;
    background: #000;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 8px 10px;
    font-family: var(--font-mono);
    font-size: 11px;
    overflow-x: auto;
    white-space: pre-wrap;
    word-break: break-all;
    max-height: 200px;
    overflow-y: auto;
    color: #aaa;
  }

  .error-msg { font-size: 12px; color: var(--danger); background: #1a0606; border: 1px solid #3d1010; border-radius: var(--radius); padding: 8px 10px; }

  .actions { display: flex; gap: 8px; flex-wrap: wrap; }
</style>

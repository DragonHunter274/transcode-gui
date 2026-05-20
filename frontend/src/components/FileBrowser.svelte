<script>
  import { api, fmtSize } from '../lib/api.js';

  let { jobs } = $props();

  let currentPath = $state(null);
  let listing = $state(null);
  let loading = $state(false);
  let error = $state(null);
  let sortBy = $state('size'); // 'size' | 'name'
  let vmafTarget = $state(95);
  let adding = $state(new Set());
  let addedMsg = $state({});

  async function navigate(path) {
    loading = true;
    error = null;
    try {
      listing = await api.files(path);
      currentPath = listing.path;
    } catch (e) {
      error = e.message;
    } finally {
      loading = false;
    }
  }

  $effect(() => { navigate(null); });

  function jobStatusFor(path) {
    const j = jobs.find(j => j.source_path === path);
    return j?.status ?? null;
  }

  async function addToQueue(entry) {
    if (adding.has(entry.path)) return;
    adding = new Set([...adding, entry.path]);
    try {
      await api.addJob(entry.path, vmafTarget);
      addedMsg = { ...addedMsg, [entry.path]: 'Queued!' };
      setTimeout(() => {
        const { [entry.path]: _, ...rest } = addedMsg;
        addedMsg = rest;
      }, 2000);
    } catch (e) {
      addedMsg = { ...addedMsg, [entry.path]: '✗ ' + e.message };
      setTimeout(() => {
        const { [entry.path]: _, ...rest } = addedMsg;
        addedMsg = rest;
      }, 3000);
    } finally {
      adding = new Set([...adding].filter(p => p !== entry.path));
    }
  }

  let files = $derived(
    listing?.entries.filter(e => !e.is_dir) ?? []
  );

  let dirs = $derived(
    listing?.entries.filter(e => e.is_dir) ?? []
  );

  let sortedFiles = $derived(
    [...files].sort((a, b) =>
      sortBy === 'size'
        ? (b.size ?? 0) - (a.size ?? 0)
        : a.name.localeCompare(b.name)
    )
  );

  // Breadcrumb segments
  let breadcrumbs = $derived(() => {
    if (!listing) return [];
    const mediaRoot = listing.media_root;
    const rel = listing.path.slice(mediaRoot.length).replace(/^\//, '');
    const parts = rel ? rel.split('/') : [];
    const crumbs = [{ label: 'Media', path: mediaRoot }];
    let acc = mediaRoot;
    for (const p of parts) {
      acc = acc + '/' + p;
      crumbs.push({ label: p, path: acc });
    }
    return crumbs;
  });
</script>

<div class="browser">
  <div class="toolbar">
    <div class="breadcrumb">
      {#each breadcrumbs() as crumb, i}
        {#if i > 0}<span class="sep">/</span>{/if}
        <button class="crumb" onclick={() => navigate(crumb.path)}>{crumb.label}</button>
      {/each}
    </div>
    <div class="controls">
      <label>
        VMAF target:
        <input type="number" min="60" max="100" step="1" bind:value={vmafTarget} style="width:60px" />
      </label>
      <label>
        Sort:
        <select bind:value={sortBy}>
          <option value="size">Size ↓</option>
          <option value="name">Name</option>
        </select>
      </label>
    </div>
  </div>

  {#if error}
    <div class="error">{error}</div>
  {:else if loading}
    <div class="empty">Loading…</div>
  {:else if listing}
    <div class="list">
      {#if listing.parent}
        <div class="row dir" onclick={() => navigate(listing.parent)} onkeydown={(e) => e.key === 'Enter' && navigate(listing.parent)} role="button" tabindex="0">
          <span class="icon">📁</span>
          <span class="name">..</span>
        </div>
      {/if}

      {#each dirs as dir}
        <div class="row dir" onclick={() => navigate(dir.path)} onkeydown={(e) => e.key === 'Enter' && navigate(dir.path)} role="button" tabindex="0">
          <span class="icon">📁</span>
          <span class="name">{dir.name}</span>
        </div>
      {/each}

      {#each sortedFiles as file}
        {@const status = jobStatusFor(file.path)}
        {@const msg = addedMsg[file.path]}
        <div class="row file" class:in-queue={status && status !== 'done'}>
          <span class="icon">🎬</span>
          <span class="name" title={file.path}>{file.name}</span>
          <span class="size mono">{fmtSize(file.size)}</span>
          <span class="ext">{file.ext}</span>
          <span class="status-col">
            {#if status}
              <span class="status-pill status-{status}">{status.replace('_', ' ')}</span>
            {/if}
          </span>
          <span class="action">
            {#if msg}
              <span class="msg" class:ok={!msg.startsWith('✗')}>{msg}</span>
            {:else if status && status !== 'failed' && status !== 'cancelled'}
              <span class="muted">{status === 'done' ? 'Done' : 'Queued'}</span>
            {:else}
              <button
                class="primary"
                onclick={() => addToQueue(file)}
                disabled={adding.has(file.path)}
              >
                {adding.has(file.path) ? '…' : 'Queue'}
              </button>
            {/if}
          </span>
        </div>
      {/each}

      {#if dirs.length === 0 && sortedFiles.length === 0}
        <div class="empty">No video files here</div>
      {/if}
    </div>
  {/if}
</div>

<style>
  .browser { display: flex; flex-direction: column; height: 100%; }

  .toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 16px;
    border-bottom: 1px solid var(--border);
    gap: 12px;
    flex-wrap: wrap;
  }

  .breadcrumb { display: flex; align-items: center; gap: 2px; flex-wrap: wrap; }
  .crumb { background: none; border: none; color: var(--accent); padding: 2px 4px; font-size: 13px; }
  .crumb:hover { text-decoration: underline; }
  .sep { color: var(--muted); }

  .controls { display: flex; align-items: center; gap: 12px; }
  label { display: flex; align-items: center; gap: 6px; color: var(--muted); font-size: 13px; }

  .list { flex: 1; overflow-y: auto; }

  .row {
    display: grid;
    grid-template-columns: 24px 1fr 90px 50px 120px 110px;
    align-items: center;
    gap: 8px;
    padding: 8px 16px;
    border-bottom: 1px solid var(--border);
    transition: background 0.1s;
  }
  .row:hover { background: var(--surface); }
  .row.dir { cursor: pointer; color: var(--muted); }
  .row.dir:hover { color: var(--text); }
  .row.in-queue { opacity: 0.6; }

  .icon { font-size: 15px; }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .size { text-align: right; color: var(--muted); font-size: 12px; }
  .ext { color: var(--muted); font-size: 11px; text-transform: uppercase; }
  .status-col { display: flex; align-items: center; }
  .action { display: flex; align-items: center; justify-content: flex-end; }

  .msg { font-size: 12px; }
  .msg.ok { color: var(--success); }
  .msg:not(.ok) { color: var(--danger); }
  .muted { color: var(--muted); font-size: 12px; }

  .error { padding: 20px; color: var(--danger); }
  .empty { padding: 40px; text-align: center; color: var(--muted); }
</style>

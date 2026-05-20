<script>
  import FileBrowser from './components/FileBrowser.svelte';
  import JobQueue from './components/JobQueue.svelte';
  import VideoComparison from './components/VideoComparison.svelte';

  let activeTab = $state('browse');
  let jobs = $state([]);
  let compareJob = $state(null);

  function applyEvent(msg) {
    if (msg.type === 'ping') return;
    if (msg.type === 'job_update' || msg.type === 'job_created') {
      const idx = jobs.findIndex(j => j.id === msg.data.id);
      if (idx >= 0) jobs[idx] = msg.data;
      else jobs = [...jobs, msg.data];
    } else if (msg.type === 'job_deleted') {
      jobs = jobs.filter(j => j.id !== msg.data.id);
      if (compareJob?.id === msg.data.id) compareJob = null;
    }
  }

  $effect(() => {
    const es = new EventSource('/api/events');
    es.onmessage = (e) => {
      try { applyEvent(JSON.parse(e.data)); } catch {}
    };
    es.onerror = () => { /* auto-reconnects */ };
    return () => es.close();
  });

  let queueCount = $derived(
    jobs.filter(j => ['pending', 'crf_searching', 'encoding'].includes(j.status)).length
  );
  let doneCount = $derived(jobs.filter(j => j.status === 'done').length);
  let failedCount = $derived(jobs.filter(j => j.status === 'failed').length);
</script>

{#if compareJob}
  <VideoComparison job={compareJob} onClose={() => compareJob = null} />
{:else}
  <div class="layout">
    <header>
      <span class="logo">⚡ Transcoder</span>
      <nav>
        <button class:active={activeTab === 'browse'} onclick={() => activeTab = 'browse'}>
          Browse
        </button>
        <button class:active={activeTab === 'queue'} onclick={() => activeTab = 'queue'}>
          Queue{#if queueCount > 0}<span class="badge">{queueCount}</span>{/if}
          {#if failedCount > 0}<span class="badge err">{failedCount}</span>{/if}
        </button>
        <button class:active={activeTab === 'done'} onclick={() => activeTab = 'done'}>
          Done{#if doneCount > 0}<span class="badge">{doneCount}</span>{/if}
        </button>
      </nav>
    </header>

    <main>
      {#if activeTab === 'browse'}
        <FileBrowser {jobs} />
      {:else if activeTab === 'queue'}
        <JobQueue
          {jobs}
          statuses={['crf_searching', 'encoding', 'pending', 'failed', 'cancelled']}
        />
      {:else}
        <JobQueue
          {jobs}
          statuses={['done']}
          onCompare={(job) => { compareJob = job; }}
        />
      {/if}
    </main>
  </div>
{/if}

<style>
  .layout { display: flex; flex-direction: column; height: 100vh; }

  header {
    display: flex;
    align-items: center;
    gap: 24px;
    padding: 0 20px;
    height: 48px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
  }

  .logo { font-weight: 700; font-size: 15px; letter-spacing: -0.01em; }

  nav { display: flex; gap: 4px; }
  nav button {
    background: none;
    border: none;
    color: var(--muted);
    padding: 6px 12px;
    border-radius: var(--radius);
    font-size: 13px;
    display: flex;
    align-items: center;
  }
  nav button:hover { background: var(--surface2); color: var(--text); }
  nav button.active { background: var(--surface2); color: var(--text); }

  .badge { background: var(--accent); color: #fff; border-radius: 10px; font-size: 11px; min-width: 18px; height: 18px; padding: 0 5px; margin-left: 5px; display: inline-flex; align-items: center; justify-content: center; }
  .badge.err { background: var(--danger); }

  main { flex: 1; overflow: hidden; }
</style>

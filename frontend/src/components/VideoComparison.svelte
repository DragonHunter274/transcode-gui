<script>
  import { api, fmtSize } from '../lib/api.js';

  let { job, onClose } = $props();

  let v1 = $state(null); // source video element
  let v2 = $state(null); // transcoded video element
  let syncing = false;
  let playing = $state(false);
  let currentTime = $state(0);
  let duration = $state(0);
  let v1Error = $state(false);
  let v2Error = $state(false);

  function basename(path) {
    return path?.split('/').pop() ?? path;
  }

  function sync(from, to) {
    if (syncing || !to) return;
    syncing = true;
    to.currentTime = from.currentTime;
    syncing = false;
  }

  function onV1Seeked() { if (v1 && v2) sync(v1, v2); }
  function onV2Seeked() { if (v1 && v2) sync(v2, v1); }

  function onV1Play() { if (v2 && v2.paused) v2.play().catch(() => {}); playing = true; }
  function onV1Pause() { if (v2 && !v2.paused) v2.pause(); playing = false; }

  function onV1TimeUpdate() {
    if (v1) {
      currentTime = v1.currentTime;
      duration = v1.duration || 0;
    }
  }

  function togglePlay() {
    if (!v1) return;
    if (v1.paused) { v1.play().catch(() => {}); } else { v1.pause(); }
  }

  function seek(e) {
    if (!v1 || !duration) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    v1.currentTime = (x / rect.width) * duration;
  }

  function formatTime(s) {
    if (!isFinite(s)) return '0:00';
    const m = Math.floor(s / 60);
    const ss = Math.floor(s % 60).toString().padStart(2, '0');
    return `${m}:${ss}`;
  }

  async function keep() {
    if (!confirm('Delete the original and keep the transcoded version?')) return;
    try {
      await api.keepTranscoded(job.id);
      onClose();
    } catch (e) { alert(e.message); }
  }

  async function discard() {
    if (!confirm('Delete the transcoded version and keep the original?')) return;
    try {
      await api.discardTranscoded(job.id);
      onClose();
    } catch (e) { alert(e.message); }
  }

  let savings = $derived(() => {
    if (!job.source_size || !job.output_size) return null;
    const pct = ((job.source_size - job.output_size) / job.source_size * 100).toFixed(1);
    const saved = fmtSize(Math.abs(job.source_size - job.output_size));
    const bigger = job.output_size > job.source_size;
    return { pct, saved, bigger };
  });
</script>

<div class="comparison">
  <div class="top-bar">
    <button onclick={onClose}>← Back</button>
    <div class="title">Side-by-side Comparison</div>
    <div class="top-actions">
      <button class="success" onclick={keep}>Keep transcoded</button>
      <button class="danger" onclick={discard}>Discard</button>
    </div>
  </div>

  <div class="videos">
    <div class="video-panel">
      <div class="video-label">
        <span class="label-title">Original</span>
        <span class="label-meta">{fmtSize(job.source_size)} · {basename(job.source_path)}</span>
      </div>
      <!-- svelte-ignore a11y_media_has_caption -->
      <video
        bind:this={v1}
        src={api.videoUrl(job.source_path)}
        onseeked={onV1Seeked}
        onplay={onV1Play}
        onpause={onV1Pause}
        ontimeupdate={onV1TimeUpdate}
        onerror={() => v1Error = true}
        preload="metadata"
      ></video>
      {#if v1Error}
        <div class="video-error">Browser cannot play this format.<br>Try Chrome/Safari for H.265 support.</div>
      {/if}
    </div>

    <div class="video-panel">
      <div class="video-label">
        <span class="label-title">Transcoded (H.265, CRF {job.crf})</span>
        <span class="label-meta">
          {fmtSize(job.output_size)}
          {#if savings()}
            · <span class:saving={!savings().bigger} class:growing={savings().bigger}>
              {savings().bigger ? '+' : '-'}{savings().pct}% ({savings().saved})
            </span>
          {/if}
        </span>
      </div>
      <!-- svelte-ignore a11y_media_has_caption -->
      <video
        bind:this={v2}
        src={api.videoUrl(job.output_path)}
        onseeked={onV2Seeked}
        onerror={() => v2Error = true}
        preload="metadata"
      ></video>
      {#if v2Error}
        <div class="video-error">Browser cannot play H.265/MKV.<br>Chrome 108+ on Mac/Windows may work.</div>
      {/if}
    </div>
  </div>

  <div class="controls">
    <button class="play-btn" onclick={togglePlay}>{playing ? '⏸' : '▶'}</button>

    <div class="seek-bar" onclick={seek} onkeydown={(e) => { if (e.key === 'ArrowRight') v1.currentTime += 5; if (e.key === 'ArrowLeft') v1.currentTime -= 5; }} role="slider" aria-valuenow={currentTime} aria-valuemax={duration} tabindex="0">
      <div class="seek-fill" style="width: {duration ? currentTime / duration * 100 : 0}%"></div>
    </div>

    <span class="time mono">{formatTime(currentTime)} / {formatTime(duration)}</span>
  </div>
</div>

<style>
  .comparison { display: flex; flex-direction: column; height: 100vh; background: #000; }

  .top-bar {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 8px 16px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
  }
  .title { flex: 1; font-weight: 600; }
  .top-actions { display: flex; gap: 8px; }

  .videos { flex: 1; display: grid; grid-template-columns: 1fr 1fr; gap: 2px; overflow: hidden; min-height: 0; }

  .video-panel { display: flex; flex-direction: column; background: #000; overflow: hidden; position: relative; }

  .video-label {
    display: flex;
    flex-direction: column;
    padding: 6px 10px;
    background: rgba(0,0,0,0.6);
    position: absolute;
    top: 0; left: 0; right: 0;
    z-index: 1;
  }
  .label-title { font-size: 12px; font-weight: 600; color: #fff; }
  .label-meta { font-size: 11px; color: #aaa; }

  video { width: 100%; height: 100%; object-fit: contain; }

  .video-error {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    background: #111;
    color: var(--muted);
    font-size: 13px;
    line-height: 1.6;
    padding: 20px;
  }

  .saving { color: var(--success); }
  .growing { color: var(--warn); }

  .controls {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 16px;
    background: var(--surface);
    border-top: 1px solid var(--border);
    flex-shrink: 0;
  }

  .play-btn { font-size: 18px; width: 40px; height: 36px; padding: 0; display: flex; align-items: center; justify-content: center; }

  .seek-bar {
    flex: 1;
    height: 8px;
    background: var(--surface2);
    border-radius: 4px;
    cursor: pointer;
    overflow: hidden;
  }
  .seek-fill { height: 100%; background: var(--accent); border-radius: 4px; pointer-events: none; }

  .time { font-size: 12px; color: var(--muted); white-space: nowrap; }
</style>

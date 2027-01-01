// Capture stays in memory. Only the existing confirmation buttons submit a file.
export function pcmWave(samples: Float32Array): File {
  const count = Math.min(samples.length, 320000);
  if (!count) throw new Error("Empty audio");
  const bytes = new ArrayBuffer(44 + 2 * count);
  const view = new DataView(bytes);
  function label(at: number, value: string) {
    for (let i = 0; i < value.length; i++) view.setUint8(at + i, value.charCodeAt(i));
  }
  label(0, "RIFF");
  view.setUint32(4, 36 + 2 * count, true);
  label(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true);
  view.setUint32(28, 32000, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  label(36, "data");
  view.setUint32(40, 2 * count, true);
  for (let i = 0; i < count; i++) {
    const n = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(44 + 2 * i, Math.round(n * (n < 0 ? 32768 : 32767)), true);
  }
  return new File([bytes], "push-to-talk.wav", {type: "audio/wav"});
}

export function bindTalk(button: HTMLButtonElement, ready: (file: File) => void,
                         report: (text: string, busy: boolean) => void) {
  const listeners = new AbortController();
  const options = {signal: listeners.signal};
  let generation = 0;
  let owner: number | "keyboard" | null = null;
  let recorder: MediaRecorder | undefined;
  let timer: number | undefined;
  let processing = false;
  function release() {
    window.clearTimeout(timer);
    const current = recorder;
    recorder = undefined;
    owner = null;
    if (current) {
      try { if (current.state !== "inactive") current.stop(); }
      finally { current.stream.getTracks().forEach(track => track.stop()); }
    }
  }
  function cancel(reason = "Recording discarded.") {
    generation++;
    processing = false;
    release();
    if (!listeners.signal.aborted) report(reason, false);
  }
  function finish() {
    if (owner === null) return;
    if (!recorder) return cancel("Released before microphone access was ready. Hold again to record.");
    processing = true;
    report("Preparing local audio…", true);
    release();
  }
  async function begin(source: number | "keyboard") {
    if (button.disabled || owner !== null || processing || document.hidden) return;
    const token = ++generation;
    owner = source;
    report("Waiting for microphone permission…", true);
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1}, video: false});
      if (token !== generation) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      const rec = new MediaRecorder(stream);
      recorder = rec;
      const chunks: Blob[] = [];
      rec.ondataavailable = event => {
        if (token === generation && event.data.size) chunks.push(event.data);
      };
      rec.onerror = () => { if (token === generation) cancel("Microphone interrupted."); };
      rec.onstop = async () => {
        if (token !== generation) return;
        if (!processing) return cancel("Microphone interrupted.");
        try {
          const ctx = new OfflineAudioContext(1, 1, 16000);
          const audio = await ctx.decodeAudioData(await new Blob(chunks).arrayBuffer());
          if (token !== generation) return;
          const mono = new Float32Array(Math.min(audio.length, 320000));
          for (let c = 0; c < audio.numberOfChannels; c++) {
            const channel = audio.getChannelData(c);
            for (let i = 0; i < mono.length; i++) mono[i] += channel[i] / audio.numberOfChannels;
          }
          ready(pcmWave(mono));
          processing = false;
          report("Recording ready. Confirm recognition or discard it.", false);
        } catch {
          if (token === generation) cancel("No usable audio. Hold longer or choose a WAV file.");
        }
      };
      rec.start();
      timer = window.setTimeout(finish, 20000);
      report("Recording locally. Release to finish or press Escape to discard.", true);
    } catch {
      stream?.getTracks().forEach(track => track.stop());
      if (token === generation) cancel("Microphone unavailable. Check permissions or select a WAV file.");
    }
  }
  button.addEventListener("pointerdown", e => {
    if (!e.isPrimary || e.button !== 0 || owner !== null || processing) return;
    button.setPointerCapture(e.pointerId);
    void begin(e.pointerId);
  }, options);
  button.addEventListener("pointerup", e => { if (owner === e.pointerId) finish(); }, options);
  for (const event of ["pointercancel", "lostpointercapture"] as const) {
    button.addEventListener(event, e => { if (owner === e.pointerId) cancel(); }, options);
  }
  button.addEventListener("keydown", e => {
    if (e.code !== "Space" && e.code !== "Enter") return;
    e.preventDefault();
    if (!e.repeat) void begin("keyboard");
  }, options);
  button.addEventListener("keyup", e => {
    if (owner === "keyboard" && (e.code === "Space" || e.code === "Enter")) finish();
  }, options);
  function interrupt() { if (owner !== null || processing) cancel(); }
  window.addEventListener("keydown", e => { if (e.key === "Escape") interrupt(); }, options);
  window.addEventListener("blur", interrupt, options);
  window.addEventListener("pagehide", interrupt, options);
  button.addEventListener("blur", interrupt, options);
  document.addEventListener("visibilitychange", () => { if (document.hidden) interrupt(); }, options);
  const observer = new IntersectionObserver(entries => {
    if (entries.some(entry => !entry.isIntersecting)) interrupt();
  });
  observer.observe(button);
  return () => { listeners.abort(); observer.disconnect(); cancel(); };
}

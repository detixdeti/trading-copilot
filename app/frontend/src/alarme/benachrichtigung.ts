import type { Alarm } from "../api/typen";
import { istNeu } from "../zustand/alarmGedaechtnis";

let audioCtx: AudioContext | null = null;

function getAudioCtx(): AudioContext {
  if (!audioCtx) {
    audioCtx = new AudioContext();
  }
  return audioCtx;
}

function beep(): void {
  try {
    const ctx = getAudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.frequency.value = 880;
    gain.gain.setValueAtTime(0.3, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.4);
    osc.start(ctx.currentTime);
    osc.stop(ctx.currentTime + 0.4);
  } catch {
    // audio not available
  }
}

let blinkInterval: ReturnType<typeof setInterval> | null = null;
const originalTitle = document.title;

function startTabBlink(text: string): void {
  if (blinkInterval) return;
  let an = true;
  blinkInterval = setInterval(() => {
    document.title = an ? `🔔 ${text}` : originalTitle;
    an = !an;
  }, 900);
  setTimeout(stopTabBlink, 15_000);
}

export function stopTabBlink(): void {
  if (blinkInterval) {
    clearInterval(blinkInterval);
    blinkInterval = null;
  }
  document.title = originalTitle;
}

export function verarbeiteAlarme(
  alarme: Alarm[],
  onNeu: (alarm: Alarm) => void,
): void {
  for (const alarm of alarme) {
    if (!istNeu(alarm.isin, alarm.art, alarm.t)) continue;
    beep();
    startTabBlink(alarm.text);
    onNeu(alarm);
  }
}

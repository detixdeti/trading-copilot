/**
 * Format timestamps for TradingView Lightweight Charts.
 * Intraday: UTC seconds → local time string in the exchange timezone.
 * Daily: "YYYY-MM-DD" passed through as-is.
 */

export function zeitformatierer(zeitzone: string) {
  const fmt = new Intl.DateTimeFormat("de-DE", {
    timeZone: zeitzone,
    hour: "2-digit",
    minute: "2-digit",
  });
  return (ts: number) => fmt.format(new Date(ts * 1000));
}

export function achsenformatierer(zeitzone: string) {
  const fmtZeit = new Intl.DateTimeFormat("de-DE", {
    timeZone: zeitzone,
    hour: "2-digit",
    minute: "2-digit",
  });
  const fmtTag = new Intl.DateTimeFormat("de-DE", {
    timeZone: zeitzone,
    day: "2-digit",
    month: "2-digit",
  });
  return (ts: number, _tickType: unknown) => {
    const d = new Date(ts * 1000);
    if (ts > 1_000_000_000_000) {
      // Milliseconds (shouldn't happen in LWC but guard anyway)
      return fmtZeit.format(ts);
    }
    // Check if it looks like an intraday timestamp (seconds, > 1_000_000)
    return fmtZeit.format(d) + "\n" + fmtTag.format(d);
  };
}

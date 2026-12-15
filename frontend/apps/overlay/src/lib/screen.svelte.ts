// Start, break and end screen: polls /api/screens/<id>/state and counts down
// on the server's clock.

export interface ScreenData {
  screen: {
    title: string;
    subtitle: string;
    lang: "de" | "en";
    background: "dark" | "transparent";
    countdown_label: string;
    countdown_done: string;
    logo_seconds: number;
    ends_at: string | null;
  };
  now: string;
  highscore: { rank: number; nickname: string; score: number }[];
  next_match: { round_name: string; players: string[] } | null;
  logos: string[];
}

export function screenId(pathname: string = location.pathname): string | null {
  return /^\/screen\/([a-z]+)$/.exec(pathname)?.[1] ?? null;
}

/** "9:05", "1:00:00"; rounded up, so 0:00 means it is over. */
export function clock(ms: number): string {
  const total = Math.max(0, Math.ceil(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const two = (n: number): string => String(n).padStart(2, "0");
  return h ? `${h}:${two(m)}:${two(total % 60)}` : `${m}:${two(total % 60)}`;
}

class ScreenFeed {
  data = $state.raw<ScreenData | null>(null);
  /** Server time now, ticking. */
  now = $state(Date.now());
  #offset = 0;

  start(id: string): () => void {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const load = async (): Promise<void> => {
      try {
        const response = await fetch(`/api/screens/${id}/state`, { cache: "no-store" });
        if (response.ok) {
          const next = (await response.json()) as ScreenData;
          this.#offset = Date.parse(next.now) - Date.now();
          this.data = next;
        }
      } catch {
        // NestrisLTM restarts: keep the last picture, the countdown runs on.
      }
      if (!stopped) timer = setTimeout(load, 2000);
    };
    void load();
    const tick = setInterval(() => (this.now = Date.now() + this.#offset), 200);
    return () => {
      stopped = true;
      clearTimeout(timer);
      clearInterval(tick);
    };
  }
}

export const feed = new ScreenFeed();

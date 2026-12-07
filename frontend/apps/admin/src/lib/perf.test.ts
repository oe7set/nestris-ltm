import { describe, expect, it } from "vitest";
import {
  captureLevel,
  dropLevel,
  engineLevel,
  fpsLevel,
  linkLevel,
  overallLevel,
  sparkline,
  worst,
  avgMhz,
  diskLevel,
  duration,
  hostLevel,
  memLevel,
  psiLevel,
  tempLevel,
  throttleLevel,
  type LinkStats,
  type StationHost,
  type StationPerf,
} from "./perf";

// Station 1 of the event: full clock, cool, plenty of room.
const host = (h: Partial<StationHost>): StationHost => ({
  cpu_model: "AMD GX-415GA SOC",
  cores: 4,
  cpu_mhz: [1497, 1497, 1497, 1497],
  cpu_mhz_max: 1500,
  throttled: false,
  cpu_pct: 70,
  cpu_temp_c: 54,
  gpu_temp_c: 55,
  temp_crit_c: 70,
  power_w: null,
  power_source: null,
  power_cap_w: 15,
  mem_total_mb: 7382,
  mem_used_mb: 732,
  swap_used_mb: 0,
  psi_cpu: 5,
  psi_mem: 0,
  psi_io: 0,
  load5: 2.3,
  load15: 2,
  station_cpu_pct: 133,
  ffmpeg_cpu_pct: 42,
  disk_free_gb: 80,
  disk_total_gb: 110,
  uptime_s: 5400,
  ...h,
});

describe("host levels", () => {
  it("a healthy station is green", () => {
    expect(hostLevel(host({}))).toBe("ok");
    expect(avgMhz(host({}))).toBe(1497);
  });

  it("throttling is red", () => {
    // Station 3/4: held at 800 MHz under load.
    const slow = host({ cpu_mhz: [798, 798, 798, 798], throttled: true, psi_cpu: 43 });
    expect(throttleLevel(slow)).toBe("bad");
    expect(hostLevel(slow)).toBe("bad");
    expect(avgMhz(slow)).toBe(798);
    expect(throttleLevel(host({ cpu_mhz: [] }))).toBe("none");
    expect(throttleLevel(null)).toBe("none");
  });

  it("temperature against fixed limits and the critical limit", () => {
    expect(tempLevel(host({ cpu_temp_c: 76, temp_crit_c: null }))).toBe("warn");
    expect(tempLevel(host({ cpu_temp_c: 61 }))).toBe("bad"); // crit 70 - 10
    expect(tempLevel(host({ cpu_temp_c: 86, temp_crit_c: null }))).toBe("bad");
    expect(tempLevel(host({ cpu_temp_c: null }))).toBe("none");
  });

  it("memory, pressure and disk thresholds", () => {
    expect(memLevel(host({ mem_total_mb: 1000, mem_used_mb: 850 }))).toBe("warn");
    expect(memLevel(host({ mem_total_mb: 1000, mem_used_mb: 950 }))).toBe("bad");
    expect(psiLevel(host({ psi_cpu: 25 }))).toBe("warn");
    expect(psiLevel(host({ psi_cpu: 45 }))).toBe("bad");
    expect(diskLevel(host({ disk_free_gb: 3 }))).toBe("warn");
    expect(diskLevel(host({ disk_free_gb: 1 }))).toBe("bad");
  });

  it("formats durations", () => {
    expect(duration(5400)).toBe("1 h 30 min");
    expect(duration(2 * 86400 + 7200)).toBe("2 d 2 h");
    expect(duration(null)).toBe("–");
  });
});

const perf = (p: Partial<StationPerf>): StationPerf => ({
  capture_fps: 50,
  fps: 50,
  target_fps: 50,
  drop_rate: 0,
  missing: 0,
  dropped_total: 0,
  missing_total: 0,
  engine_ms_p50: 5,
  engine_ms_p95: 8,
  frame_age_ms_p95: 10,
  live_hz: 30,
  size: "720x576",
  cpu_pct: 50,
  load1: 1,
  ...p,
});

const link = (l: Partial<LinkStats>): LinkStats => ({
  rx_hz: 30,
  received: 100,
  lost: 0,
  loss_rate: 0,
  restarts: 0,
  sequenced: true,
  frame_age_ms: 7,
  transport_ms: 3,
  clock_skew: false,
  ...l,
});

describe("perf levels", () => {
  it("rates fps against the target", () => {
    expect(fpsLevel(perf({}))).toBe("ok");
    expect(fpsLevel(perf({ fps: 45 }))).toBe("warn");
    expect(fpsLevel(perf({ fps: 30 }))).toBe("bad");
    expect(fpsLevel(perf({ target_fps: null, capture_fps: 25, fps: 25 }))).toBe("ok");
    expect(fpsLevel(null)).toBe("none");
  });

  it("flags capture gaps and drops", () => {
    expect(captureLevel(perf({ missing: 2 }))).toBe("warn");
    expect(captureLevel(perf({ capture_fps: 30 }))).toBe("bad");
    expect(dropLevel(perf({ drop_rate: 0.02 }))).toBe("warn");
    expect(dropLevel(perf({ drop_rate: 0.2 }))).toBe("bad");
  });

  it("rates the engine against the frame budget", () => {
    // 50 fps = 20 ms per frame.
    expect(engineLevel(perf({ engine_ms_p95: 13 }))).toBe("ok");
    expect(engineLevel(perf({ engine_ms_p95: 17 }))).toBe("warn");
    expect(engineLevel(perf({ engine_ms_p95: 25 }))).toBe("bad");
  });

  it("ignores links of stations without sequence numbers", () => {
    expect(linkLevel(link({ sequenced: false, loss_rate: 0.5 }))).toBe("none");
    expect(linkLevel(link({ loss_rate: 0.1 }))).toBe("bad");
  });

  it("combines to the worst level", () => {
    expect(worst("none", "ok")).toBe("ok");
    expect(worst("ok", "bad", "warn")).toBe("bad");
    expect(overallLevel(perf({}), link({}))).toBe("ok");
    expect(overallLevel(perf({ drop_rate: 0.03 }), link({}))).toBe("warn");
    expect(overallLevel(null, null)).toBe("none");
  });
});

describe("sparkline", () => {
  it("scales values into the box and skips gaps", () => {
    expect(sparkline([0, 50], 100, 10)).toBe("0.0,10.0 100.0,0.0");
    expect(sparkline([25, null, 50], 100, 10, 50)).toBe("0.0,5.0 100.0,0.0");
    expect(sparkline([1], 100, 10)).toBe("");
  });
});

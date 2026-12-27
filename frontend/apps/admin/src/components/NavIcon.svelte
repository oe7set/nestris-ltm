<script lang="ts">
  // Icons of the main menu, drawn for NestrisLTM (no third-party set).
  let { name }: { name: string } = $props();

  const PATHS: Record<string, string> = {
    dashboard: "M3 9.5 10 3l7 6.5V17h-4.5v-4.5h-5V17H3z",
    regie: "M3 5h14v8H3zM7 17h6M10 13v4M8.6 7.2v3.6L11.8 9z",
    tournament: "M3 4h5v4H3M3 12h5v4H3M8 6h4v8H8M12 10h5",
    players: "M7.5 9.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM2 16.5c.4-3.3 2.4-5 5.5-5s5.1 1.7 5.5 5M13 3.8a3 3 0 0 1 0 5.4M15 12c1.8.7 2.8 2.2 3 4.5",
    games: "M3 7h4V3h6v4h4v6h-4M7 7v6M7 13H3v4h10v-4M7 7h6v6H7",
    events: "M3 5h14v12H3zM3 9h14M7 3v4M13 3v4",
    results: "M6 3h8v5a4 4 0 0 1-8 0zM6 5H3c0 3 1 4 3.2 4.2M14 5h3c0 3-1 4-3.2 4.2M10 12v3M6.5 17h7",
    studio: "M3 4h14v10H3zM6 17h8M3 11l4-3.5 3.5 3L13 8.5l4 3.5",
    stations: "M3 4h14v9H3zM7 17h6M10 13v4M6 7h3M6 10h6",
    audit: "M5 3h10v14H5zM8 7h4M8 10h4M8 13h2.5",
    updates: "M16.5 8A7 7 0 0 0 4 6.5M3.5 3v4h4M3.5 12A7 7 0 0 0 16 13.5M16.5 17v-4h-4",
    database: "M4 5.5C4 4 6.5 3 10 3s6 1 6 2.5S13.5 8 10 8 4 7 4 5.5ZM4 5.5v9C4 16 6.5 17 10 17s6-1 6-2.5v-9M4 10c0 1.5 2.5 2.5 6 2.5s6-1 6-2.5",
    spool: "M3 12l2.5-8h9L17 12v5H3zM3 12h4l1 2h4l1-2h4",
    settings: "M3 6h6M13 6h4M3 14h3M10 14h7M11 8a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM8 16a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
    pages: "M6 3h7l4 4v8H6zM13 3v4h4M3 6v11h10",
    search: "M9 15A6 6 0 1 0 9 3a6 6 0 0 0 0 12ZM13.5 13.5 17 17",
    logout: "M12 4V3H4v14h8v-1M8 10h9M14 7l3 3-3 3",
    collapse: "M3 4h14v12H3zM8 4v12M14 8l-2 2 2 2",
    expand: "M3 4h14v12H3zM8 4v12M12 8l2 2-2 2",
  };
</script>

<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d={PATHS[name] ?? ""} /></svg>

<style>
  svg {
    flex: none;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>

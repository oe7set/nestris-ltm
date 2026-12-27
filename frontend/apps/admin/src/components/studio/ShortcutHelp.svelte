<script lang="ts">
  // Every shortcut of the studio at a glance (key "?").
  import { t, type MessageKey } from "../../lib/i18n.svelte";
  import Modal from "../Modal.svelte";

  let { onclose }: { onclose: () => void } = $props();

  // "ctrl", "shift" ... are translated key names, the rest is printed as it is.
  const GROUPS: { title: MessageKey; keys: [string[], MessageKey][] }[] = [
    {
      title: "keys.group_view",
      keys: [
        [["ctrl", "wheel"], "keys.zoom"],
        [["space", "drag"], "keys.pan"],
        [["0"], "keys.fit"],
        [["1"], "keys.full"],
        [["2"], "keys.selection"],
        [["+", "/", "−"], "keys.steps"],
        [["ctrl", "panels"], "keys.panels"],
        [["ctrl", "B"], "keys.menu"],
      ],
    },
    {
      title: "keys.group_move",
      keys: [
        [["arrows"], "keys.nudge"],
        [["shift", "arrows"], "keys.nudge_big"],
        [["alt", "drag"], "keys.free"],
        [["alt"], "keys.distance"],
        [["shift", "alt", "H", "/", "V"], "keys.centre"],
        [["shift", "drag"], "keys.ratio"],
        [["ctrl", "drag"], "keys.from_centre"],
      ],
    },
    {
      title: "keys.group_edit",
      keys: [
        [["ctrl", "Z", "/", "Y"], "keys.undo"],
        [["ctrl", "C", "/", "X", "/", "V"], "keys.clipboard"],
        [["ctrl", "D"], "keys.duplicate"],
        [["ctrl", "alt", "C", "/", "V"], "keys.style"],
        [["ctrl", "A"], "keys.all"],
        [["del"], "keys.delete"],
        [["esc"], "keys.none"],
        [["ctrl", "S"], "keys.save"],
      ],
    },
  ];
  const NAMED = new Set(["ctrl", "shift", "alt", "space", "drag", "wheel", "arrows", "del", "esc", "panels"]);
  const label = (k: string): string => (NAMED.has(k) ? t(`keys.k_${k}` as MessageKey) : k);
</script>

<Modal title={t("keys.title")} {onclose} wide>
  <div class="groups">
    {#each GROUPS as g (g.title)}
      <section>
        <h2>{t(g.title)}</h2>
        <dl>
          {#each g.keys as [combo, what] (what)}
            <dt>
              {#each combo as k, i (i)}{#if k === "/"}<span class="muted">/</span>{:else}<kbd>{label(k)}</kbd>{/if}{/each}
            </dt>
            <dd>{t(what)}</dd>
          {/each}
        </dl>
      </section>
    {/each}
  </div>
</Modal>

<style>
  .groups {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 20px;
  }
  dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 6px 12px;
    margin: 0;
    align-items: center;
  }
  dt {
    display: flex;
    gap: 4px;
    justify-content: flex-end;
  }
  dd {
    margin: 0;
  }
  kbd {
    padding: 1px 6px;
    border: 1px solid var(--line);
    border-radius: 4px;
    background: var(--panel-2);
    font: inherit;
    font-size: 12px;
    white-space: nowrap;
  }
</style>

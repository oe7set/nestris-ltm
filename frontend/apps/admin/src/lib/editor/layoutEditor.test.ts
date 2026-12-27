import { describe, expect, it } from "vitest";
import type { LayoutDefinition } from "../studio";
import { LayoutEditor } from "./layoutEditor.svelte";

function def(): LayoutDefinition {
  return {
    schema: 1,
    slots: 2,
    pairs: [[0, 1]],
    elements: [
      { id: "board-a", type: "board", slot: 0, x: 100, y: 100, w: 336, h: 696 },
      { id: "board-b", type: "board", slot: 1, x: 1400, y: 100, w: 336, h: 696, locked: true },
    ],
  };
}

describe("LayoutEditor", () => {
  it("records every edit for undo and redo, and load starts over", () => {
    const ed = new LayoutEditor();
    ed.load(def());
    expect(ed.canUndo).toBe(false);
    ed.selected = ["board-a"];
    ed.nudge(8, 0);
    ed.patch("board-a", { hidden: true });
    expect(ed.def.elements[0]).toMatchObject({ x: 108, hidden: true });
    ed.undo();
    expect(ed.def.elements[0]!.hidden).toBeUndefined();
    ed.undo();
    expect(ed.def.elements[0]!.x).toBe(100);
    expect(ed.canUndo).toBe(false);
    ed.redo();
    expect(ed.def.elements[0]!.x).toBe(108);
    ed.load(def());
    expect(ed.canUndo || ed.canRedo).toBe(false);
  });

  it("fits a playfield box to its content, centred, in one undo step", () => {
    const ed = new LayoutEditor();
    ed.load({ ...def(), elements: [{ id: "board-a", type: "board", slot: 0, x: 100, y: 100, w: 500, h: 696 }] });
    ed.selected = ["board-a"];
    ed.fitToContent();
    const b = ed.def.elements[0]!;
    expect(b.w).toBeLessThan(500);
    expect(b.h).toBeLessThanOrEqual(696);
    expect(Math.abs(b.x + b.w / 2 - 350)).toBeLessThanOrEqual(1); // still centred
    ed.undo();
    expect(ed.def.elements[0]!.w).toBe(500);
  });

  it("sets props of several elements in one undo step, per element if asked", () => {
    const ed = new LayoutEditor();
    ed.load(def());
    ed.setProps((e) => ({ text_size: e.id === "board-a" ? 16 : 24 }), ["board-a", "board-b"]);
    expect(ed.def.elements.map((e) => e.props?.text_size)).toEqual([16, 24]);
    ed.setProps({ text_size: null }, ["board-a"]);
    expect(ed.def.elements[0]!.props).toEqual({});
    ed.undo();
    ed.undo();
    expect(ed.def.elements.every((e) => !e.props)).toBe(true);
  });

  it("changes nothing while a fixed layout is shown", () => {
    const ed = new LayoutEditor();
    ed.load(def());
    ed.editable = false;
    ed.selected = ["board-a"];
    ed.nudge(8, 0);
    ed.removeSelected();
    expect(ed.def.elements).toHaveLength(2);
    expect(ed.def.elements[0]!.x).toBe(100);
  });

  it("keeps locked elements in place and centres the selection on the stage", () => {
    const ed = new LayoutEditor();
    ed.load(def());
    ed.selected = ["board-b"];
    ed.removeSelected();
    expect(ed.def.elements).toHaveLength(2); // locked: not deleted
    ed.selected = ["board-a"];
    ed.centreSelected("both");
    expect(ed.def.elements[0]).toMatchObject({ x: (1920 - 336) / 2, y: (1080 - 696) / 2 });
  });

  it("adds new elements to the chosen slot and selects them", () => {
    const ed = new LayoutEditor();
    ed.load(def());
    ed.addSlot = 1;
    ed.add("next");
    const added = ed.def.elements.at(-1)!;
    expect(added).toMatchObject({ type: "next", slot: 1 });
    expect(ed.selected).toEqual([added.id]);
  });

  it("moves layers by drag, alone or as a selection, and names them", () => {
    const ed = new LayoutEditor();
    const at = { type: "frame" as const, x: 0, y: 0, w: 50, h: 50 };
    ed.load({ schema: 1, slots: 1, pairs: [], elements: ["a", "b", "c", "d"].map((id, z) => ({ id, ...at, z })) });
    const order = (): string => ed.ordered.map((e) => e.id).join("");
    ed.moveLayer("a", "c", "above");
    expect(order()).toBe("bcad");
    ed.moveLayer("d", "b", "below");
    expect(order()).toBe("dbca");
    ed.selected = ["a", "d"];
    ed.moveLayer("a", "b", "above"); // both, in their own order
    expect(order()).toBe("bdac");
    ed.moveLayer("a", "d", "above"); // onto itself: nothing
    expect(order()).toBe("bdac");
    ed.rename("a", "  Logo ");
    expect(ed.def.elements.find((e) => e.id === "a")?.name).toBe("Logo");
    ed.rename("a", "");
    expect("name" in ed.def.elements.find((e) => e.id === "a")!).toBe(false);
    ed.undo();
    ed.undo();
    expect(order()).toBe("bdac");
    ed.undo();
    expect(order()).toBe("dbca");
  });

  it("places a picture in its own proportions", () => {
    const ed = new LayoutEditor();
    ed.load(def());
    ed.addImage({ id: "f".repeat(64), name: "Logo.png" }, { w: 300, h: 100 }, 500, 400);
    expect(ed.one).toMatchObject({ type: "image", name: "Logo", x: 350, y: 350, w: 300, h: 100, props: { image: "f".repeat(64) } });
    ed.copyStyle();
    ed.addImage({ id: "e".repeat(64), name: "B.png" }, { w: 10, h: 10 });
    ed.pasteStyle();
    expect(ed.one?.props?.image).toBe("e".repeat(64)); // the picture is content, not style
  });
});

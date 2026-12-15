import { mount } from "svelte";
import "./overlay.css";
import "./nes.css";
import App from "./App.svelte";
import ScreenApp from "./ScreenApp.svelte";
import { screenId } from "./lib/screen.svelte";

const target = document.getElementById("app");
if (!target) throw new Error("#app missing");

// /screen/<id> is the start/break/end screen, everything else a scene.
const screen = screenId();
export default screen ? mount(ScreenApp, { target, props: { id: screen } }) : mount(App, { target });

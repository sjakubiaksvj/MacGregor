/**
 * The Claude desktop app can install this artifact as an app with its own window and icon (the `desktop`
 * capability). Outside Claude (the offline HTML file) `window.claude` does not exist and all of this is skipped.
 */

// biome-ignore lint/suspicious/noExplicitAny: the platform object is untyped here on purpose
type Desktop = any;

let cached: Promise<Desktop | null> | null = null;

export function getDesktop(): Promise<Desktop | null> {
  if (cached) return cached;
  // biome-ignore lint/suspicious/noExplicitAny: see above
  const claude = (window as any).claude;
  cached = claude?.use ? Promise.resolve(claude.use("desktop")).catch(() => null) : Promise.resolve(null);
  return cached;
}

/** The app icon: a dark anchor on the Quote Audit gradient tile (the same drawing as the favicon and the header). */
export function drawAppIcon(size = 256): string {
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const g = c.getContext("2d");
  if (!g) return "";
  const k = size / 32;
  const grad = g.createLinearGradient(0, 0, size, size);
  grad.addColorStop(0, "#5AA0DC");
  grad.addColorStop(0.4, "#8FD6C9");
  grad.addColorStop(0.7, "#F3C38A");
  grad.addColorStop(1, "#F0784A");
  g.fillStyle = grad;
  g.beginPath();
  g.roundRect(0, 0, size, size, 9 * k);
  g.fill();
  g.scale(k, k);
  g.strokeStyle = "#07121D";
  g.lineWidth = 2.3;
  g.lineCap = "round";
  g.lineJoin = "round";
  g.beginPath();
  g.arc(16, 8.2, 2.5, 0, Math.PI * 2);
  g.stroke();
  g.stroke(new Path2D("M16 10.7V25.5M10.8 14.3h10.4M7.5 18.5c0 4.3 3.8 7 8.5 7s8.5-2.7 8.5-7"));
  return c.toDataURL("image/png");
}

/** Gives the installed app its anchor icon. Runs only inside the app's own window. */
export async function setAppIcon(): Promise<void> {
  const d = await getDesktop();
  if (d?.app?.dock?.setIcon) await d.app.dock.setIcon(drawAppIcon()).catch(() => undefined);
}

export type InstallState = "available" | "installed" | "unavailable";

export async function installState(): Promise<InstallState> {
  const d = await getDesktop();
  if (!d?.install) return "unavailable";
  if (d.app) return "unavailable"; // already running as the app
  return (await d.install.state().catch(() => "unavailable")) as InstallState;
}

/** Must be called straight from a click. */
export async function installOrOpen(state: InstallState): Promise<string> {
  const d = await getDesktop();
  if (!d?.install) return "unavailable";
  if (state === "installed" && d.install.open) return d.install.open();
  return d.install.request();
}

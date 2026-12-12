// Night studio comes in two modes: dark (the default) and light. The choice is kept in this browser.
const KEY = "co-theme";
export const getTheme = () => { try { return localStorage.getItem(KEY) === "light" ? "light" : "dark"; } catch { return "dark"; } };
export function applyTheme(t = getTheme()) {
  if (t === "light") document.documentElement.dataset.theme = "light";
  else delete document.documentElement.dataset.theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", t === "light" ? "#F5F6F8" : "#0D1117");
}
export function setTheme(t) { try { localStorage.setItem(KEY, t); } catch { /* private mode */ } applyTheme(t); window.dispatchEvent(new Event("themechange")); }

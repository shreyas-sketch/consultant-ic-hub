// The app has one look now (Neel, light). Night is kept in the stylesheet but no longer offered.
const KEY = "co-theme";
export const getTheme = () => "day";
export function applyTheme() {
  delete document.documentElement.dataset.theme;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", "#FFFFFF");
}
export function setTheme(t) { localStorage.setItem(KEY, t); applyTheme(t); }

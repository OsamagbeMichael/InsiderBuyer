// The watchlist lives in the visitor's own browser. No account, and nothing about it is stored on our side.
import { useSyncExternalStore } from "react";
import { parse, type Saved } from "./saved";

const KEY = "watchlist";

const read = () => {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null; // storage is switched off in this browser
  }
};

export function change(edit: (list: Saved[]) => Saved[]) {
  try {
    localStorage.setItem(KEY, JSON.stringify(edit(parse(read()))));
  } catch {
    return;
  }
  window.dispatchEvent(new Event(KEY)); // "storage" only fires in the other tabs
}

function subscribe(listener: () => void) {
  window.addEventListener(KEY, listener);
  window.addEventListener("storage", listener);
  return () => {
    window.removeEventListener(KEY, listener);
    window.removeEventListener("storage", listener);
  };
}

/** The saved text, or undefined while the server renders and we can't know yet. */
export const useSavedText = () => useSyncExternalStore<string | null | undefined>(subscribe, read, () => undefined);

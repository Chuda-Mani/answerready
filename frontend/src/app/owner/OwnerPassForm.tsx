"use client";

import { type FormEvent, useState, useSyncExternalStore } from "react";

import { clearOwnerPass, getOwnerPass, setOwnerPass, subscribeOwnerPass } from "@/lib/ownerPass";

const MIN_LENGTH = 24; // same minimum as the backend (app/limits.py)

export function OwnerPassForm() {
  // Read from this browser's storage, and update when it changes. On the server: not saved.
  const saved = useSyncExternalStore(subscribeOwnerPass, () => Boolean(getOwnerPass()), () => false);
  const [value, setValue] = useState("");
  const [message, setMessage] = useState("");

  function save(event: FormEvent) {
    event.preventDefault();
    if (value.trim().length < MIN_LENGTH) {
      setMessage(`The pass is at least ${MIN_LENGTH} characters. Check you copied all of it.`);
      return;
    }
    setOwnerPass(value);
    setValue("");
    setMessage("Saved. Your checks from this browser now skip the daily limit.");
  }

  function remove() {
    clearOwnerPass();
    setMessage("Removed from this browser.");
  }

  return (
    <div className="glass mt-6 rounded-2xl p-5">
      <p className="text-sm font-semibold text-ink">
        Status:{" "}
        <span className={saved ? "text-status-good" : "text-muted"}>
          {saved ? "owner pass saved on this browser" : "no owner pass on this browser"}
        </span>
      </p>
      <form onSubmit={save} className="mt-4 flex flex-col gap-3 sm:flex-row">
        <label htmlFor="owner-pass" className="sr-only">
          Owner pass
        </label>
        <input
          id="owner-pass"
          type="password"
          autoComplete="off"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="Paste the owner pass"
          className="min-w-0 flex-1 rounded-xl border border-line bg-bg px-3 py-2.5 text-sm text-ink outline-none focus:border-accent"
        />
        <button type="submit" className="rounded-xl bg-[#ff7a4a] px-4 py-2.5 text-sm font-semibold text-[#140a05] transition hover:bg-[#ff9468]">
          Save
        </button>
      </form>
      {saved && (
        <button type="button" onClick={remove} className="mt-3 text-sm font-medium text-muted underline-offset-4 hover:underline">
          Remove from this browser
        </button>
      )}
      {message && (
        <p role="status" className="mt-3 text-sm text-muted">
          {message}
        </p>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { Menu, X } from "lucide-react";

export function SiteNav() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <header className="site-header" id="top">
      <div className="arch-frame site-nav">
        <a className="brand-link" href="#top" aria-label="ModelVerse home">
          <svg width="26" height="26" viewBox="0 0 48 48" aria-hidden="true">
            <rect width="48" height="48" rx="13" fill="#DCD0FF" stroke="#171717" strokeWidth="2.6" />
            <rect x="11" y="18" width="12" height="12" rx="4" fill="#F5F5F5" stroke="#171717" strokeWidth="2.4" />
            <rect x="25" y="14" width="12" height="16" rx="4" fill="#8E6BD8" stroke="#171717" strokeWidth="2.4" />
            <circle cx="17" cy="24" r="1.9" fill="#171717" />
            <circle cx="31" cy="20" r="1.9" fill="#F5F5F5" />
          </svg>
          <span>ModelVerse</span>
        </a>

        <div className="nav-spacer" aria-hidden="true" />

        <button
          type="button"
          className="nav-menu-btn"
          aria-expanded={open}
          aria-controls="primary-nav"
          aria-label={open ? "Close navigation menu" : "Open navigation menu"}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? <X size={18} aria-hidden="true" /> : <Menu size={18} aria-hidden="true" />}
        </button>

        <nav id="primary-nav" className={`nav-links${open ? " open" : ""}`} aria-label="Primary navigation">
          <a href="#factory" onClick={() => setOpen(false)}>How it works</a>
          <a href="#evidence" onClick={() => setOpen(false)}>Evidence</a>
          <a href="#replay" onClick={() => setOpen(false)}>Replay</a>
          <a
            href="https://github.com/PrathamKapoor/ModelVerse"
            target="_blank"
            rel="noreferrer"
            onClick={() => setOpen(false)}
          >
            GitHub
          </a>
        </nav>
      </div>
    </header>
  );
}

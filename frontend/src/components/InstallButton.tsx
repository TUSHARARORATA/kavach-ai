"use client";

import { useEffect, useState } from "react";

/** Chrome/Edge fire this event when the page can be installed. It is not in the standard TS DOM types yet. */
interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

type Platform = "ios" | "android" | "desktop";

function detectPlatform(): Platform {
  const ua = navigator.userAgent;
  // iPadOS reports itself as a Mac, so also check for a touch screen.
  if (/iPhone|iPad|iPod/.test(ua) || (ua.includes("Macintosh") && navigator.maxTouchPoints > 1)) return "ios";
  if (/Android/.test(ua)) return "android";
  return "desktop";
}

function isInstalled(): boolean {
  return window.matchMedia("(display-mode: standalone)").matches || (navigator as Navigator & { standalone?: boolean }).standalone === true;
}

/**
 * "Install app" for every device:
 *  - Android / desktop Chrome & Edge: opens the browser's own install dialog.
 *  - iPhone / iPad (Safari, Chrome, Edge): iOS has no install dialog, so we show the Share -> Add to Home Screen steps.
 *  - Anything else, or when the browser is holding back its prompt (e.g. right after an uninstall): show the menu steps.
 */
export function InstallButton({ appName = "Kavach", compact = false }: { appName?: string; compact?: boolean }) {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null);
  const [installed, setInstalled] = useState(false);
  const [platform, setPlatform] = useState<Platform>("desktop");
  const [help, setHelp] = useState(false);

  useEffect(() => {
    /* eslint-disable react-hooks/set-state-in-effect */
    setInstalled(isInstalled());
    setPlatform(detectPlatform());
    /* eslint-enable react-hooks/set-state-in-effect */
    const onPrompt = (e: Event) => {
      e.preventDefault(); // keep the event so our own button can open the dialog later
      setDeferred(e as BeforeInstallPromptEvent);
    };
    const onInstalled = () => {
      setInstalled(true);
      setDeferred(null);
      setHelp(false);
    };
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  if (installed) return null;

  const onClick = async () => {
    if (deferred) {
      await deferred.prompt();
      const choice = await deferred.userChoice;
      setDeferred(null); // a prompt event can only be used once
      if (choice.outcome === "accepted") setInstalled(true);
      return;
    }
    setHelp(true);
  };

  return (
    <>
      <button
        onClick={onClick}
        aria-label={`Install ${appName} app`}
        className={
          compact
            ? "rounded-lg border border-white/15 px-3 py-2 text-sm font-semibold text-gray-100 hover:bg-gray-800"
            : "w-full rounded-xl border border-white/15 py-3 text-base font-semibold text-gray-100 hover:bg-gray-800"
        }
      >
        ⬇ Install app
      </button>

      {help && (
        <div className="fixed inset-0 z-[60] flex items-end justify-center bg-black/70 p-4 sm:items-center" role="dialog" aria-modal="true" aria-label="How to install" onClick={() => setHelp(false)}>
          <div className="w-full max-w-md rounded-2xl border border-white/10 bg-gray-900 p-6 text-left text-gray-100 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-bold">Install {appName}</h2>
              <button onClick={() => setHelp(false)} className="rounded-lg px-2 py-1 text-gray-400 hover:bg-gray-800" aria-label="Close">
                ✕
              </button>
            </div>
            {platform === "ios" && (
              <ol className="list-decimal space-y-2 pl-5 text-sm">
                <li>
                  Tap the <b>Share</b> button (the square with an arrow). In Safari it is in the bottom bar; in Chrome or Edge it is in the address bar.
                </li>
                <li>
                  Scroll down and tap <b>Add to Home Screen</b>.
                </li>
                <li>
                  Tap <b>Add</b>. {appName} now opens full-screen from your home screen.
                </li>
              </ol>
            )}
            {platform === "android" && (
              <>
                <ol className="list-decimal space-y-2 pl-5 text-sm">
                  <li>
                    Tap the <b>⋮</b> menu at the top right of Chrome.
                  </li>
                  <li>
                    Tap <b>Install app</b> (or <b>Add to Home screen</b> → <b>Install</b>).
                  </li>
                  <li>Open {appName} from your home screen or app drawer.</li>
                </ol>
                <p className="mt-3 text-xs text-gray-400">
                  If you uninstalled {appName} recently, Chrome hides its automatic install pop-up for a while. The menu option above always works. In Samsung Internet use <b>Menu → Add page to → Home screen</b>.
                </p>
              </>
            )}
            {platform === "desktop" && (
              <ol className="list-decimal space-y-2 pl-5 text-sm">
                <li>
                  <b>Chrome or Edge:</b> click the install icon at the right end of the address bar, or open the <b>⋮</b> menu → <b>Cast, save and share</b> → <b>Install page as app</b>.
                </li>
                <li>
                  <b>Safari on Mac:</b> choose <b>File → Add to Dock</b>.
                </li>
              </ol>
            )}
          </div>
        </div>
      )}
    </>
  );
}

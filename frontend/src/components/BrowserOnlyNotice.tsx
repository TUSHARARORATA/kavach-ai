import { FULL_VERSION_URL, REPO_URL } from "@/lib/site";

export function BrowserOnlyNotice() {
  return (
    <aside aria-label="About this copy" className="no-print border-b border-amber-400/20 bg-amber-950/40 px-4 py-2 text-center text-xs leading-relaxed text-amber-100/90">
      <b>Browser-only copy.</b> No live Gemini here: calls are checked by Kavach&apos;s keyword rules, which miss many scams that the full app catches. The{" "}
      <a href={FULL_VERSION_URL} target="_blank" rel="noreferrer" className="underline">
        full version
      </a>{" "}
      uses Gemini (while its server is online).{" "}
      <a href={REPO_URL} target="_blank" rel="noreferrer" className="underline">
        Source on GitHub
      </a>
    </aside>
  );
}

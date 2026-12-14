/**
 * Said where the result was: it is gone because an input changed.
 *
 * A result that quietly disappears reads as a glitch; one that is replaced by
 * the reason reads as the app doing its job (T-0101). It is for the screen
 * only -- a printed report holds results, not the history of edits.
 */
export function StaleNote({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <p
      role="status"
      data-testid="stale-note"
      className="no-print rounded border border-foreground/15 px-3 py-2 text-xs text-muted"
    >
      An input changed, so the previous result was cleared. Compute again to see
      the result for these inputs.
    </p>
  );
}

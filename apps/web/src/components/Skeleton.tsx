// Shown while a screen loads: grey shapes where the cards will be, so she sees the page
// coming instead of a lone "…". aria-busy tells a screen reader the same thing.
export function Skeleton({ cards = 3 }: { cards?: number }) {
  return (
    <div className="skeleton" aria-busy="true" aria-live="polite">
      <div className="sk sk-title" />
      <div className="sk sk-sub" />
      {Array.from({ length: cards }, (_, i) => <div key={i} className="sk sk-card" />)}
    </div>
  )
}

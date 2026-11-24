export default function EmptyState({ title, description, action }) {
  return (
    <div className="empty-state">
      <span className="empty-state__mark" aria-hidden="true">
        ∅
      </span>
      <strong>{title}</strong>
      {description ? <p>{description}</p> : null}
      {action}
    </div>
  );
}

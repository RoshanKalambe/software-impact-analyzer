export default function EmptyState({ icon, title, message, action }) {
    return (
        <div className="empty-state">
            {icon && <div className="empty-icon">{icon}</div>}
            <div className="empty-title">{title}</div>
            {message && <div className="empty-message">{message}</div>}
            {action && <div className="empty-action">{action}</div>}
        </div>
    );
}

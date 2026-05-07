function formatDate(value) {
  if (!value) {
    return "Just now";
  }
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export default function TicketList({
  tickets,
  activeTicketId,
  onSelect,
  eyebrow = "Queue",
  title = "Tickets",
  emptyMessage = "No tickets yet.",
}) {
  return (
    <section className="panel ticket-list">
      <div className="panel-header">
        <p className="eyebrow">{eyebrow}</p>
        <h2>{title}</h2>
      </div>
      <div className="ticket-list-body">
        {tickets.length === 0 ? (
          <p className="muted">{emptyMessage}</p>
        ) : null}
        {tickets.map((ticket) => (
          <button
            key={ticket.id}
            className={`ticket-card ${activeTicketId === ticket.id ? "ticket-card-active" : ""}`}
            onClick={() => onSelect(ticket.id)}
            type="button"
          >
            <div className="ticket-card-top">
              <strong>{ticket.ticket_number}</strong>
              <span className={`status status-${ticket.status.toLowerCase()}`}>{ticket.status}</span>
            </div>
            <h3>{ticket.title}</h3>
            <p>{ticket.description}</p>
            <span className="meta">{formatDate(ticket.created_at)}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

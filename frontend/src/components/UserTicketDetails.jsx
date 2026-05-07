export default function UserTicketDetails({ details }) {
  if (!details) {
    return (
      <section className="panel panel-accent empty-state">
        <p className="eyebrow">User View</p>
        <h2>Select one of your tickets</h2>
        <p>Open a ticket from the list to see its triage status, assigned team, and reply history.</p>
      </section>
    );
  }

  const { ticket, ai_analysis: analysis, replies } = details;
  const latestReply = replies[0];

  return (
    <section className="panel panel-accent details-panel">
      <div className="panel-header">
        <div>
          <p className="eyebrow">Ticket Details</p>
          <h2>{ticket.title}</h2>
        </div>
        <span className={`status status-${ticket.status.toLowerCase()}`}>{ticket.status}</span>
      </div>

      <div className="detail-grid">
        <div className="detail-block">
          <span className="detail-label">Ticket Number</span>
          <strong>{ticket.ticket_number}</strong>
        </div>
        <div className="detail-block">
          <span className="detail-label">Description</span>
          <p>{ticket.description}</p>
        </div>
      </div>

      <div className="analysis-box">
        <div className="analysis-header">
          <div>
            <p className="eyebrow">Current Triage</p>
            <h3>AI Status</h3>
          </div>
          <span className="automation-pill">
            {analysis ? "Triage ready" : "Waiting for triage"}
          </span>
        </div>

        {analysis ? (
          <div className="analysis-grid">
            <div className="detail-block">
              <span className="detail-label">Severity</span>
              <strong>{analysis.severity}</strong>
            </div>
            <div className="detail-block">
              <span className="detail-label">Category</span>
              <strong>{analysis.category}</strong>
            </div>
            <div className="detail-block">
              <span className="detail-label">Assigned Team</span>
              <strong>{analysis.assigned_team}</strong>
            </div>
            <div className="detail-block">
              <span className="detail-label">Draft Reply Status</span>
              <p>The support team is working from an AI-prepared draft response.</p>
            </div>
          </div>
        ) : (
          <p className="muted">Your ticket is waiting for automatic triage.</p>
        )}
      </div>

      <div className="history-box">
        <div className="panel-header">
          <p className="eyebrow">Latest Response</p>
          <h3>Support Update</h3>
        </div>
        {latestReply ? (
          <article className="history-card">
            <div className="history-card-top">
              <strong>{latestReply.email_sent ? "Sent to your email" : "Saved by support team"}</strong>
              <span>{latestReply.replied_at}</span>
            </div>
            <p>{latestReply.reply_text}</p>
          </article>
        ) : (
          <p className="muted">No final response has been posted yet.</p>
        )}
      </div>
    </section>
  );
}

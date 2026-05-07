import { useEffect, useState } from "react";

export default function TicketDetails({
  currentProfile,
  details,
  onSubmitReply,
  isSubmittingReply,
}) {
  const [replyText, setReplyText] = useState("");

  useEffect(() => {
    setReplyText(details?.ai_analysis?.draft_reply || "");
  }, [details?.ai_analysis?.draft_reply]);

  if (!details) {
    return (
      <section className="panel panel-accent empty-state">
        <p className="eyebrow">Engineer Console</p>
        <h2>Select a ticket</h2>
        <p>Pick a ticket from the queue to inspect automatic AI triage and submit a final reply.</p>
      </section>
    );
  }

  const { ticket, ai_analysis: analysis, assigned_engineer: assignedEngineer, replies } = details;

  async function handleReplySubmit(event) {
    event.preventDefault();
    await onSubmitReply({
      ticket_id: ticket.id,
      replied_by: currentProfile.id,
      reply_text: replyText,
    });
  }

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
            <p className="eyebrow">AI Triage</p>
            <h3>Classification</h3>
          </div>
          <span className="automation-pill">
            {analysis ? "Automatic triage complete" : "Waiting for automatic triage"}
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
              <span className="detail-label">Assigned Engineer</span>
              <strong>{assignedEngineer?.full_name || "No engineer matched yet"}</strong>
              <p>{assignedEngineer?.email || "Create a matching engineer profile to auto-fill this."}</p>
            </div>
            <div className="detail-block">
              <span className="detail-label">Draft Reply</span>
              <p>{analysis.draft_reply}</p>
            </div>
          </div>
        ) : (
          <p className="muted">
            No AI analysis yet. The backend will populate this automatically after ticket creation.
          </p>
        )}
      </div>

      <form className="reply-box" onSubmit={handleReplySubmit}>
        <div className="reply-header">
          <div>
            <p className="eyebrow">Final Reply</p>
            <h3>Engineer Response</h3>
          </div>
          <button className="button" disabled={isSubmittingReply} type="submit">
            {isSubmittingReply ? "Saving..." : "Save Reply"}
          </button>
        </div>
        <div className="detail-block detail-block-inline">
          <span className="detail-label">Submitting As</span>
          <strong>{currentProfile.full_name}</strong>
          <p>{currentProfile.email}</p>
        </div>
        <label className="field">
          <span>Reply Text</span>
          <textarea
            rows="7"
            value={replyText}
            onChange={(event) => setReplyText(event.target.value)}
            placeholder="Edit the AI draft into the final response."
            required
          />
        </label>
      </form>

      <div className="history-box">
        <div className="panel-header">
          <p className="eyebrow">Reply History</p>
          <h3>Stored Replies</h3>
        </div>
        {replies.length === 0 ? <p className="muted">No replies have been submitted yet.</p> : null}
        {replies.map((reply) => (
          <article className="history-card" key={reply.id}>
            <div className="history-card-top">
              <strong>{reply.replied_by}</strong>
              <span>{reply.email_sent ? "Email sent" : "Not emailed yet"}</span>
            </div>
            <p>{reply.reply_text}</p>
          </article>
        ))}
      </div>
    </section>
  );
}

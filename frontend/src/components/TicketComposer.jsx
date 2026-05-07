import { useState } from "react";

const initialForm = {
  title: "",
  description: "",
};

export default function TicketComposer({ onCreate, isCreating }) {
  const [form, setForm] = useState(initialForm);

  function updateField(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    await onCreate(form);
    setForm(initialForm);
  }

  return (
    <section className="panel panel-soft">
      <div className="panel-header">
        <p className="eyebrow">User Portal</p>
        <h2>Raise a new ticket</h2>
      </div>
      <form className="stack-lg" onSubmit={handleSubmit}>
        <label className="field">
          <span>Title</span>
          <input
            name="title"
            value={form.title}
            onChange={updateField}
            placeholder="Email is bouncing"
            required
          />
        </label>
        <label className="field">
          <span>Description</span>
          <textarea
            name="description"
            value={form.description}
            onChange={updateField}
            placeholder="Describe the issue the helpdesk agent should triage."
            rows="5"
            required
          />
        </label>
        <button className="button button-primary" disabled={isCreating} type="submit">
          {isCreating ? "Creating..." : "Create Ticket"}
        </button>
        <p className="muted">Ticket numbers are generated automatically by the backend.</p>
      </form>
    </section>
  );
}

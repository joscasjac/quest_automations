frappe.ui.form.on('Quest ChatGPT Connection', {
  setup(frm) {
    frm.set_query('model_connection', () => ({ query: 'quest_automations.model_bridge.model_connection_query' }));
  },
  refresh(frm) {
    frm.set_intro(__('Quest Automations uses Model Connections from FAC Model Bridge for every AI request. Choose one here, or leave it empty to use the site default model from the AI Command Center. Usage limits are set on the connection.'));
    frm.add_custom_button(__('Open AI Command Center'), () => { window.location.href = '/ai'; });
    if (frappe.session.user !== 'joseph@questmediahub.com') return;
    frm.add_custom_button(__('Prepare waiting follow-ups'), async () => {
      const { message } = await frappe.call({ method: 'quest_automations.meeting_followups.retry_pending', type: 'POST' });
      frappe.msgprint(__('{0} follow-ups queued for drafting.', [message.queued]));
    });
  }
});

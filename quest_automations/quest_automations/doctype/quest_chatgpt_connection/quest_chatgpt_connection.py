import frappe
from frappe import _
from frappe.model.document import Document

# Old ChatGPT sign-in fields: kept (hidden) so no data is lost, but never edited by hand.
LEGACY_FIELDS = ('status', 'account_email', 'model', 'host_id', 'client_id', 'account_subject', 'last_error')

class QuestChatGPTConnection(Document):
    """Quest Automations AI settings: which Model Connection (FAC Model Bridge) to use."""
    def validate(self):
        from quest_automations.chatgpt_connection import require_owner
        require_owner()
        from quest_automations.protected_changes import is_internal_change
        if not is_internal_change():
            previous = self.get_doc_before_save()
            before = lambda field: (previous.get(field) if previous else '') or ''
            secret = self.get('credential_bundle') or ''
            if secret and set(secret) != {'*'} or any((self.get(field) or '') != before(field) for field in LEGACY_FIELDS):
                frappe.throw(_('Only the model connection can be changed here.'), frappe.PermissionError)
        if self.get('model_connection'):
            from quest_automations.model_bridge import check_choice
            check_choice(self.model_connection)

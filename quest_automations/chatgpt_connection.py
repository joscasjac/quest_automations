"""Owner scope for Quest Automations AI records, and its AI settings single.

The single keeps its historical name, "Quest ChatGPT Connection", so existing sites keep their data.
It now only holds `model_connection` (a FAC Model Bridge Model Connection). The old ChatGPT sign-in
fields stay in the table, hidden and unused; model calls go through model_bridge.py."""
import frappe

OWNER = 'joseph@questmediahub.com'
SETTINGS = 'Quest ChatGPT Connection'

def require_owner():
    if frappe.session.user != OWNER or 'System Manager' not in frappe.get_roles():
        frappe.throw('Only Joseph can manage this connection and approve follow-ups.', frappe.PermissionError)

def has_permission(doc=None, ptype=None, user=None, **kwargs):
    return (user or frappe.session.user) == OWNER

def permission_query(user=None):
    return '' if (user or frappe.session.user) == OWNER else '1=0'

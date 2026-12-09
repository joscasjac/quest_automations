"""Who manages Quest Automations AI on this site, and its AI settings single.

The single keeps its historical name, "Quest ChatGPT Connection", so existing sites keep their data.
It holds `model_connection` (a FAC Model Bridge Model Connection) and who runs the AI work:

- **AI manager** (`ai_manager`): approves customer follow-ups, gets the review emails, and AI work
  in background jobs runs as this user. Any System Manager can manage the AI records.
- **Send follow-ups from** (`sender_email`): an Email Account with outgoing mail on.
- **Our email domains** (`internal_domains`): bookings from these never get customer follow-ups.

The old ChatGPT sign-in fields stay in the table, hidden and unused; model calls go through
model_bridge.py."""
import frappe
from frappe import _

SETTINGS = 'Quest ChatGPT Connection'
MANAGER_ROLE = 'System Manager'


def is_manager(user=None):
    user = user or frappe.session.user
    return user not in (None, '', 'Guest') and MANAGER_ROLE in frappe.get_roles(user)


def require_owner():
    """Kept under its old name for callers: managing AI records and approving follow-ups."""
    if not is_manager():
        frappe.throw(_('Only a System Manager can manage Quest Automations AI and approve follow-ups.'), frappe.PermissionError)


def has_permission(doc=None, ptype=None, user=None, **kwargs):
    return is_manager(user)


def permission_query(user=None):
    return '' if is_manager(user) else '1=0'


def _setting(field):
    try:
        value = frappe.db.get_single_value(SETTINGS, field)
    except Exception:  # field not migrated yet
        return None
    return value if isinstance(value, str) and value.strip() else None


def manager():
    """The AI manager: the setting when it is an enabled System Manager, else the first enabled
    System Manager who is a real person, else Administrator."""
    user = _setting('ai_manager')
    if user and frappe.db.get_value('User', user, 'enabled') and is_manager(user):
        return user
    rows = frappe.db.sql('''select distinct u.name from `tabUser` u join `tabHas Role` r on r.parent = u.name
        where r.role = %s and u.enabled = 1 and u.user_type = 'System User'
        and u.name not in ('Administrator', 'Guest') order by u.creation asc limit 1''', MANAGER_ROLE)
    return rows[0][0] if rows else 'Administrator'


def manager_email():
    user = manager()
    return frappe.db.get_value('User', user, 'email') or (user if '@' in user else None)


def sender():
    """The address customer follow-ups are sent from."""
    return (_setting('sender_email') or manager_email() or '').strip().lower()


def internal_domains():
    domains = {d.strip().lower().lstrip('@') for d in (_setting('internal_domains') or '').replace(',', '\n').splitlines() if d.strip()}
    address = sender()
    if '@' in address:
        domains.add(address.split('@', 1)[1])
    return domains


def is_internal(address):
    """Our own people: an ERP user, or an address on one of our email domains."""
    address = (address or '').strip().lower()
    if not address:
        return False
    if frappe.db.exists('User', {'email': address, 'user_type': 'System User'}):
        return True
    return '@' in address and address.split('@', 1)[1] in internal_domains()


def business_name():
    return frappe.defaults.get_global_default('company') or frappe.db.get_single_value('Website Settings', 'app_name') or 'our company'

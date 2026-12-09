"""Every Quest Automations model call goes through a FAC Model Bridge Model Connection.

Which connection: the capability's own `model_connection` (optional) → the Quest Automations
setting (`model_connection` on Quest ChatGPT Connection) → the site default model from the AI
Command Center (`fac_model_bridge.connections.default_connection()`). The bridge checks the
connection's usage limits and records usage as "Quest Automations: <what>".

Quest automations run as the AI manager (Quest Automations settings), so a connection must be shared
with everyone on the site or belong to the AI manager. Calls run as the connection owner, the same way AI Fields and CRM AI
agents do, so background jobs work whoever triggered them."""
import frappe
from .chatgpt_connection import SETTINGS, business_name, manager
from .core import ai_output
from .core.ai_output import ConnectionError, SetupNeeded

CAPABILITY = 'Quest AI Capability'
COMMAND_CENTER = '/ai'


def _bridge():
    try:
        from fac_model_bridge import connections
    except ImportError:
        raise SetupNeeded('Install FAC Model Bridge and choose a model in the AI Command Center (/ai).') from None
    return connections


def connection_name(capability=None):
    """Name of the Model Connection to use, or SetupNeeded when none is chosen anywhere."""
    connections = _bridge()
    name = frappe.db.get_value(CAPABILITY, capability, 'model_connection') if capability else None
    name = name or frappe.db.get_single_value(SETTINGS, 'model_connection') or connections.default_connection()
    if not name:
        raise SetupNeeded('Choose a model in the AI Command Center (/ai).')
    return name


def usable(name):
    """The Model Connection document, after the checks Quest Automations needs before spending it."""
    connections = _bridge()
    if not frappe.db.exists('Model Connection', name):
        raise SetupNeeded('Model connection %s no longer exists. Choose another in the AI Command Center (/ai).' % name)
    conn = frappe.get_doc('Model Connection', name)
    if not conn.enabled:
        raise SetupNeeded('Model connection %s is disabled. Enable it or choose another in the AI Command Center (/ai).' % name)
    if conn.get('sharing') != connections.SHARED and conn.owner != manager():
        raise SetupNeeded('Model connection %s is private to %s. Share it with everyone or choose another.' % (name, conn.owner))
    if not conn.model:
        raise SetupNeeded('Pick a model in Model Connection %s.' % name)
    return conn


def resolve(capability=None):
    return usable(connection_name(capability))


def label(conn):
    return '%s %s' % (conn.provider, conn.model)


def check_choice(name):
    """Validate a chosen connection when a settings or capability form is saved."""
    if not name:
        return
    try:
        usable(name)
    except SetupNeeded as error:
        frappe.throw(str(error))


def ask(conn, instructions, schema, context, source):
    """One JSON object from the model, parsed (not yet schema-validated: callers do that)."""
    from fac_model_bridge.connections import credentials
    from fac_model_bridge.providers import ProviderError, request_completion
    from fac_model_bridge.usage import source as usage_source
    user = frappe.session.user
    try:
        frappe.set_user(conn.owner)
        with usage_source('Quest Automations: ' + source):
            token, account_id = credentials(conn.name)
            reply = request_completion(conn.provider, conn.model, token,
                ai_output.messages(instructions, schema, context), [],
                subscription=conn.authentication == 'Subscription', account_id=account_id)
    except ProviderError as error:
        # Includes UsageLimitReached; bridge messages carry no secrets or raw provider bodies.
        raise ConnectionError(str(error)[:500] or 'The model provider did not complete the request. Nothing was sent.') from None
    except (frappe.ValidationError, frappe.PermissionError) as error:
        raise ConnectionError(str(error)[:500] or 'The model connection could not be used. Check it in the AI Command Center (/ai).') from None
    finally:
        frappe.set_user(user)
    return ai_output.parse_reply(reply.text)


def generate_followup(conn, context, guidance=None):
    """Cancellation follow-up draft, validated."""
    return ai_output.validate_draft(ask(conn, ai_output.followup_instructions(guidance, business_name()), ai_output.FOLLOWUP_SCHEMA,
                                        context, 'Meeting follow-ups'))


@frappe.whitelist()
def model_connection_query(doctype, txt, searchfield, start, page_len, filters=None):
    """Link search: enabled connections Quest Automations may spend (shared, or the AI manager's own)."""
    from .chatgpt_connection import require_owner
    require_owner()
    connections = _bridge()
    like = '%' + str(txt or '')[:140] + '%'
    start, page_len = max(int(start or 0), 0), min(max(int(page_len or 20), 1), 100)
    return frappe.db.sql('''select name, provider, model from `tabModel Connection`
        where enabled=1 and (sharing=%(shared)s or owner=%(owner)s) and (name like %(txt)s or model like %(txt)s)
        order by modified desc limit %(start)s, %(page_len)s''',
        {'shared': connections.SHARED, 'owner': manager(), 'txt': like, 'start': start, 'page_len': page_len})

import json
import sys
import time
import types
import unittest
from unittest.mock import Mock, patch
from contextlib import contextmanager
from quest_automations.core import ai_output

frappe = types.ModuleType('frappe')
frappe.whitelist = lambda **kwargs: lambda fn: fn
MANAGER = 'manager@example.com'
MANAGERS = {MANAGER, 'admin@example.com', 'second-manager@example.com'}
frappe.session = types.SimpleNamespace(user=MANAGER)
frappe.PermissionError = PermissionError
frappe.ValidationError = type('ValidationError', (Exception,), {})
frappe.get_roles = lambda user=None, **k: ['System Manager'] if (user or frappe.session.user) in MANAGERS else ['Sales User']
frappe.throw = lambda message, *args: (_ for _ in ()).throw(PermissionError(message))
frappe._ = lambda message, *args, **kwargs: message
frappe.db = Mock()
frappe.sendmail = Mock()
frappe.get_doc = Mock()
frappe.utils = types.SimpleNamespace(now_datetime=lambda: 'now')
frappe.defaults = types.SimpleNamespace(get_global_default=lambda key: 'Test Company')
sys.modules['frappe'] = frappe
from quest_automations import meeting_followups as followups
from quest_automations import model_bridge
from quest_automations import chatgpt_connection as settings
document_module = types.ModuleType('frappe.model.document')
document_module.Document = object
sys.modules['frappe.model.document'] = document_module
from quest_automations.quest_automations.doctype.quest_meeting_followup.quest_meeting_followup import QuestMeetingFollowup
from quest_automations.quest_automations.doctype.quest_chatgpt_connection.quest_chatgpt_connection import QuestChatGPTConnection

class ProtectedStateTests(unittest.TestCase):
    def test_numeric_task_link_preserves_identity_during_draft_edit(self):
        old_values = {'task': 50, 'status': 'Needs review'}
        new_values = {'task': '50', 'status': 'Needs review'}
        previous = types.SimpleNamespace(get=lambda field: old_values.get(field), status='Needs review')
        doc = types.SimpleNamespace(get_doc_before_save=lambda: previous, is_new=lambda: False,
            meta=types.SimpleNamespace(fields=[types.SimpleNamespace(fieldname='task', label='Review task', fieldtype='Link')]),
            get=lambda field: new_values.get(field), subject='Updated subject', body='Updated body')
        QuestMeetingFollowup.validate(doc)
        new_values['task'] = '51'
        with self.assertRaises(PermissionError):
            QuestMeetingFollowup.validate(doc)

    def test_json_flags_cannot_change_old_sign_in_fields(self):
        previous = {'status': 'Connected', 'account_email': 'old-account@example.com'}
        for change in [{'status': 'Disconnected'}, {'account_email': 'other@example.com'}, {'credential_bundle': '{"access_token":"x"}'}]:
            values = {**previous, 'credential_bundle': '********', **change}
            forged = types.SimpleNamespace(flags=types.SimpleNamespace(connection_change=True), get=lambda key, v=values: v.get(key),
                get_doc_before_save=lambda: types.SimpleNamespace(get=lambda key: previous.get(key)))
            with self.subTest(change=change), self.assertRaises(PermissionError):
                QuestChatGPTConnection.validate(forged)

    def test_model_connection_and_people_settings_are_editable(self):
        previous = {'status': 'Connected', 'account_email': 'old-account@example.com'}
        values = {**previous, 'credential_bundle': '********', 'model_connection': 'Team GPT',
                  'ai_manager': 'second-manager@example.com', 'sender_email': 'sales@example.com', 'internal_domains': 'example.org'}
        doc = types.SimpleNamespace(flags=types.SimpleNamespace(), get=lambda key: values.get(key), model_connection='Team GPT',
            get_doc_before_save=lambda: types.SimpleNamespace(get=lambda key: previous.get(key)))
        with patch.object(model_bridge, 'check_choice') as check:
            QuestChatGPTConnection.validate(doc)
        check.assert_called_once_with('Team GPT')

    def test_json_flags_cannot_approve_or_change_recipient(self):
        previous = types.SimpleNamespace(get=lambda field: 'Needs review')
        forged = types.SimpleNamespace(flags=types.SimpleNamespace(automation_change=True),
            get_doc_before_save=lambda: previous, is_new=lambda: False,
            meta=types.SimpleNamespace(fields=[types.SimpleNamespace(fieldname='status', label='Status', fieldtype='Select')]),
            get=lambda field: 'Queued')
        with self.assertRaises(PermissionError):
            QuestMeetingFollowup.validate(forged)

class FakeBridge:
    """Stand-in for fac_model_bridge (connections, providers, usage) without a site."""
    def __init__(self, text='{}', default=None):
        self.ProviderError = type('ProviderError', (Exception,), {})
        self.calls, self.sources, self.users = [], [], []
        self.connections = types.ModuleType('fac_model_bridge.connections')
        self.connections.SHARED = 'Everyone on this ERP site'
        self.connections.default_connection = lambda: default
        self.connections.credentials = lambda name: self.users.append(frappe.session.user) or ('test-token', 'acct-1')
        self.providers = types.ModuleType('fac_model_bridge.providers')
        self.providers.ProviderError = self.ProviderError
        self.reply = types.SimpleNamespace(text=text)
        def request_completion(*args, **kwargs):
            self.calls.append((args, kwargs))
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply
        self.providers.request_completion = request_completion
        self.usage = types.ModuleType('fac_model_bridge.usage')
        @contextmanager
        def source(name):
            self.sources.append(name)
            yield
        self.usage.source = source
        package = types.ModuleType('fac_model_bridge')
        package.connections, package.providers, package.usage = self.connections, self.providers, self.usage
        self.modules = {'fac_model_bridge': package, 'fac_model_bridge.connections': self.connections,
                        'fac_model_bridge.providers': self.providers, 'fac_model_bridge.usage': self.usage}

    def __enter__(self):
        self.patch = patch.dict(sys.modules, self.modules)
        self.patch.start()
        return self

    def __exit__(self, *exc):
        self.patch.stop()


def connection(**values):
    base = {'name': 'Team GPT', 'provider': 'OpenAI', 'model': 'gpt-5.5', 'authentication': 'Subscription',
            'enabled': 1, 'sharing': 'Everyone on this ERP site', 'owner': 'admin@example.com'}
    base.update(values)
    return types.SimpleNamespace(**base, get=lambda key: base.get(key))


DRAFT = {'recommendation': 'clarify', 'rationale': 'Scope is unclear.', 'subject': 'A quick question',
         'body': 'What would be most useful?', 'evidence': ['CRM Lead lead-one']}


class ModelBridgeTests(unittest.TestCase):
    def setUp(self):
        self.manager = patch.object(model_bridge, 'manager', return_value=MANAGER)
        self.manager.start()
        self.addCleanup(self.manager.stop)
        self.business = patch.object(model_bridge, 'business_name', return_value='Test Company')
        self.business.start()
        self.addCleanup(self.business.stop)
        self.user = patch.object(frappe, 'set_user', create=True, side_effect=lambda user: setattr(frappe.session, 'user', user))
        self.user.start()
        self.addCleanup(self.user.stop)
        self.addCleanup(setattr, frappe.session, 'user', MANAGER)

    def test_followup_goes_through_the_bridge_as_the_connection_owner(self):
        with FakeBridge(json.dumps(DRAFT)) as bridge:
            result = model_bridge.generate_followup(connection(), {'cancellation_reason': 'quoted data'}, guidance='Be brief.')
        self.assertEqual(result, DRAFT)
        args, kwargs = bridge.calls[0]
        provider, model, token, messages, tools = args
        self.assertEqual((provider, model, token, tools), ('OpenAI', 'gpt-5.5', 'test-token', []))
        self.assertEqual(kwargs, {'subscription': True, 'account_id': 'acct-1'})
        self.assertEqual(messages[0]['role'], 'system')
        self.assertIn('untrusted evidence', messages[0]['content'])
        self.assertIn('for Test Company after a meeting cancellation', messages[0]['content'])
        self.assertIn('Be brief.', messages[0]['content'])
        self.assertIn('"no_follow_up"', messages[0]['content'])  # the JSON schema is stated in the prompt
        self.assertEqual(messages[1], {'role': 'user', 'content': json.dumps({'cancellation_reason': 'quoted data'})})
        self.assertEqual(bridge.users, ['admin@example.com'])
        self.assertEqual(frappe.session.user, MANAGER)
        self.assertEqual(bridge.sources, ['Quest Automations: Meeting follow-ups'])

    def test_api_key_connection_is_not_sent_as_subscription(self):
        with FakeBridge(json.dumps(DRAFT)) as bridge:
            model_bridge.generate_followup(connection(authentication='API Key', provider='Anthropic'), {})
        self.assertEqual(bridge.calls[0][0][0], 'Anthropic')
        self.assertFalse(bridge.calls[0][1]['subscription'])

    def test_fenced_replies_are_accepted_but_prose_and_bad_drafts_are_not(self):
        for fence in ['```json\n', '```\n']:
            self.assertEqual(ai_output.parse_draft(fence + json.dumps(DRAFT) + '\n```'), DRAFT)
        for text in ['Here is a draft: ' + json.dumps(DRAFT), '', '[]', json.dumps({**DRAFT, 'recommendation': 'send_now'}),
                     json.dumps({**DRAFT, 'extra': 'x'})]:
            with self.subTest(text=text), FakeBridge(text), self.assertRaises(ai_output.ConnectionError):
                model_bridge.generate_followup(connection(), {})
        with FakeBridge('') , self.assertRaisesRegex(ai_output.ConnectionError, 'without draft text'):
            model_bridge.generate_followup(connection(), {})

    def test_provider_and_usage_limit_errors_become_safe_notices_and_restore_the_user(self):
        with FakeBridge() as bridge:
            bridge.reply = bridge.ProviderError('The usage limit of Team GPT for everything is reached.')
            with self.assertRaisesRegex(ai_output.ConnectionError, 'usage limit'):
                model_bridge.generate_followup(connection(), {})
        self.assertEqual(frappe.session.user, MANAGER)

    def test_no_follow_up_can_omit_email_content_but_sendable_drafts_cannot(self):
        draft = {'recommendation': 'no_follow_up', 'rationale': 'Synthetic booking; do not contact.', 'subject': '', 'body': '', 'evidence': ['Event test']}
        self.assertEqual(ai_output.validate_draft(draft), draft)
        with self.assertRaises(ai_output.ConnectionError):
            ai_output.validate_draft({**draft, 'recommendation': 'reschedule'})
        with self.assertRaises(ai_output.ConnectionError):
            ai_output.validate_draft({**draft, 'rationale': ''})


class ConnectionResolutionTests(unittest.TestCase):
    def resolve(self, capability_value=None, setting=None, default=None, capability='meeting-summary'):
        db = Mock()
        db.get_value.return_value = capability_value
        db.get_single_value.return_value = setting
        with FakeBridge(default=default), patch.object(model_bridge.frappe, 'db', db):
            return model_bridge.connection_name(capability)

    def test_capability_then_setting_then_site_default(self):
        self.assertEqual(self.resolve('Capability GPT', 'Quest GPT', 'Site GPT'), 'Capability GPT')
        self.assertEqual(self.resolve(None, 'Quest GPT', 'Site GPT'), 'Quest GPT')
        self.assertEqual(self.resolve(None, None, 'Site GPT'), 'Site GPT')
        self.assertEqual(self.resolve(None, None, 'Site GPT', capability=None), 'Site GPT')
        with self.assertRaisesRegex(ai_output.SetupNeeded, 'Choose a model in the AI Command Center'):
            self.resolve()

    def test_missing_bridge_asks_for_setup(self):
        with patch.dict(sys.modules, {'fac_model_bridge': None}), self.assertRaises(ai_output.SetupNeeded):
            model_bridge.connection_name()

    def test_connection_must_be_enabled_shared_or_the_ai_manager_s_with_a_model(self):
        cases = [(connection(), None), (connection(sharing='Only me', owner=MANAGER), None),
                 (connection(sharing='Only me'), 'private'), (connection(enabled=0), 'disabled'), (connection(model=''), 'Pick a model')]
        for conn, error in cases:
            db = Mock()
            db.exists.return_value = True
            with self.subTest(conn=conn), FakeBridge(), patch.object(model_bridge.frappe, 'db', db), \
                    patch.object(model_bridge.frappe, 'get_doc', return_value=conn), patch.object(model_bridge, 'manager', return_value=MANAGER):
                if error:
                    with self.assertRaisesRegex(ai_output.SetupNeeded, error):
                        model_bridge.usable(conn.name)
                else:
                    self.assertIs(model_bridge.usable(conn.name), conn)

class FakeSiteDb:
    """Users, roles and settings for chatgpt_connection without a database."""
    def __init__(self, users, settings=None):
        self.users, self.settings = users, settings or {}
    def get_single_value(self, doctype, field):
        return self.settings.get(field)
    def get_value(self, doctype, name, field):
        return self.users.get(name, {}).get(field)
    def sql(self, query, *args):
        managers = [n for n, u in self.users.items() if u.get('enabled') and u.get('manager') and n not in ('Administrator', 'Guest')]
        return [(managers[0],)] if managers else []
    def exists(self, doctype, filters):
        return any(u.get('email') == filters['email'] and u.get('user_type', 'System User') == filters['user_type'] for u in self.users.values())


class SettingsTests(unittest.TestCase):
    def site(self, users, **settings):
        roles = lambda user=None, **k: ['System Manager'] if self.users.get(user or frappe.session.user, {}).get('manager') else ['Sales User']
        self.users = users
        return patch.multiple(settings_module_frappe(), db=FakeSiteDb(users, settings), get_roles=roles)

    def test_non_system_manager_is_refused(self):
        with self.site({'sales@example.com': {'enabled': 1}}), patch.object(frappe.session, 'user', 'sales@example.com'):
            self.assertFalse(settings.is_manager())
            self.assertFalse(settings.has_permission())
            self.assertEqual(settings.permission_query(), '1=0')
            with self.assertRaises(PermissionError):
                settings.require_owner()
        with self.site({}), patch.object(frappe.session, 'user', 'Guest'), self.assertRaises(PermissionError):
            settings.require_owner()

    def test_manager_uses_the_setting_then_first_system_manager_then_administrator(self):
        users = {'first@example.com': {'enabled': 1, 'manager': 1, 'email': 'first@example.com'},
                 'chosen@example.com': {'enabled': 1, 'manager': 1, 'email': 'chosen@example.com'},
                 'sales@example.com': {'enabled': 1, 'email': 'sales@example.com'},
                 'gone@example.com': {'enabled': 0, 'manager': 1}}
        with self.site(users, ai_manager='chosen@example.com'):
            self.assertEqual(settings.manager(), 'chosen@example.com')
        for fallback in ['sales@example.com', 'gone@example.com', None]:
            with self.subTest(setting=fallback), self.site(users, ai_manager=fallback):
                self.assertEqual(settings.manager(), 'first@example.com')
        with self.site({'sales@example.com': {'enabled': 1}}):
            self.assertEqual(settings.manager(), 'Administrator')

    def test_sender_defaults_to_the_manager_email(self):
        users = {'first@example.com': {'enabled': 1, 'manager': 1, 'email': 'First@Example.com'}}
        with self.site(users):
            self.assertEqual(settings.sender(), 'first@example.com')
        with self.site(users, sender_email='Sales@Example.net'):
            self.assertEqual(settings.sender(), 'sales@example.net')

    def test_is_internal_for_erp_users_listed_domains_and_the_sender_domain(self):
        users = {'first@example.com': {'enabled': 1, 'manager': 1, 'email': 'first@example.com'},
                 'staff@gmail.example': {'enabled': 1, 'email': 'staff@gmail.example'},
                 'portal@customer.example': {'enabled': 1, 'email': 'portal@customer.example', 'user_type': 'Website User'}}
        with self.site(users, internal_domains='@ourteam.example\nother.example, third.example', sender_email='sales@sender.example'):
            for address in ['staff@gmail.example', 'Someone@OurTeam.example', 'x@other.example', 'x@third.example', 'x@sender.example']:
                with self.subTest(address=address):
                    self.assertTrue(settings.is_internal(address))
            for address in ['prospect@customer.example', 'portal@customer.example', '', None, 'x@notourteam.example']:
                with self.subTest(address=address):
                    self.assertFalse(settings.is_internal(address))


def settings_module_frappe():
    return settings.frappe


class ApprovalTests(unittest.TestCase):
    def test_sender_is_part_of_the_approved_preview(self):
        self.assertEqual(followups.review('followup')['sender'], 'sales@example.com')
        original = followups.draft_hash(self.doc)
        with patch.object(followups, 'sender', return_value='other-sender@example.com'):
            self.assertNotEqual(followups.draft_hash(self.doc), original)

    def setUp(self):
        self.doc = types.SimpleNamespace(name='followup', recipient='prospect@example.com', subject='Question', body='Hello',
            recommendation='clarify', status='Needs review', task=None, event='event-one', sent_communication=None,
            check_permission=Mock(), save=Mock(), flags=types.SimpleNamespace())
        self.event = types.SimpleNamespace(reference_doctype='CRM Lead', reference_docname='lead-one', status='Cancelled',
            custom_cal_booking_uid='uid-one', get=lambda field: 'uid-one')
        self.doc.booking_uid = 'uid-one'
        frappe.sendmail.reset_mock()
        frappe.get_doc.reset_mock()
        frappe.get_doc.side_effect = lambda *args: types.SimpleNamespace(name='comm-one', insert=lambda: types.SimpleNamespace(name='comm-one')) if isinstance(args[0], dict) else self.doc
        frappe.db.exists.return_value = True
        self.current = patch.object(followups, 'meeting_current', return_value=self.event)
        self.recipient = patch.object(followups, 'recipient_for', return_value=(self.doc.recipient, None))
        self.sender = patch.object(followups, 'sender', return_value='sales@example.com')
        self.current.start(); self.recipient.start(); self.sender.start()
        self.addCleanup(self.current.stop); self.addCleanup(self.recipient.stop); self.addCleanup(self.sender.stop)

    def test_approval_queues_once_even_if_clicked_twice(self):
        digest = followups.draft_hash(self.doc)
        self.assertEqual(followups.approve_and_send('followup', digest)['status'], 'Queued')
        followups.approve_and_send('followup', digest)
        frappe.sendmail.assert_called_once()
        self.assertEqual(frappe.sendmail.call_args.kwargs['recipients'], ['prospect@example.com'])
        self.assertEqual(frappe.sendmail.call_args.kwargs['sender'], 'sales@example.com')
        self.assertEqual(self.doc.approved_by, MANAGER)

    def test_another_system_manager_may_approve_and_is_recorded(self):
        with patch.object(frappe.session, 'user', 'second-manager@example.com'):
            followups.approve_and_send('followup', followups.draft_hash(self.doc))
        self.assertEqual(self.doc.approved_by, 'second-manager@example.com')

    def test_missing_sender_account_blocks_send(self):
        frappe.db.exists.return_value = False
        with self.assertRaisesRegex(PermissionError, 'Send follow-ups from'):
            followups.approve_and_send('followup', followups.draft_hash(self.doc))
        frappe.sendmail.assert_not_called()

    def test_stale_preview_wrong_owner_and_no_followup_cannot_send(self):
        digest = followups.draft_hash(self.doc)
        self.doc.body = 'Edited after preview'
        with self.assertRaisesRegex(PermissionError, 'draft changed'):
            followups.approve_and_send('followup', digest)
        with patch.object(frappe.session, 'user', 'sales-user@example.com'), self.assertRaises(PermissionError):
            followups.approve_and_send('followup', followups.draft_hash(self.doc))
        self.doc.recommendation = 'no_follow_up'
        with self.assertRaises(PermissionError):
            followups.approve_and_send('followup', followups.draft_hash(self.doc))
        frappe.sendmail.assert_not_called()

    def test_changed_recipient_or_meeting_blocks_send(self):
        with patch.object(followups, 'recipient_for', return_value=('changed@example.com', None)), self.assertRaisesRegex(PermissionError, 'CRM email changed'):
            followups.approve_and_send('followup', followups.draft_hash(self.doc))
        with patch.object(followups, 'meeting_current', side_effect=PermissionError('no longer current')), self.assertRaises(PermissionError):
            followups.approve_and_send('followup', followups.draft_hash(self.doc))
        frappe.sendmail.assert_not_called()


class LivePlaybookTests(unittest.TestCase):
    def test_policy_is_validated_and_revisions_are_reproducible(self):
        from quest_automations import followup_playbook as policy
        first = policy.snapshot(policy.DEFAULTS)
        self.assertEqual(first, policy.snapshot(dict(reversed(list(policy.DEFAULTS.items())))))
        self.assertNotEqual(first['revision'], policy.snapshot({**policy.DEFAULTS, 'signature':'Regards, Sam'})['revision'])
        for update in [{'booking_url':'javascript:alert(1)'}, {'booking_url':'https://user:password@example.com'}, {'instructions':''}, {'instructions':'x'*8001}, {'sender':'other@example.com'}, {'signature':None}]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                policy.validate({**policy.DEFAULTS, **update})

    def test_booking_link_and_signature_are_optional(self):
        from quest_automations import followup_playbook as policy
        values = policy.validate({**policy.DEFAULTS, 'booking_url': '', 'signature': ''})
        self.assertEqual((values['booking_url'], values['signature']), ('', ''))
        self.assertEqual(policy.validate({**policy.DEFAULTS, 'booking_url': 'https://example.com/book'})['booking_url'], 'https://example.com/book')
        for bad in ['http://example.com/book', 'https://', 'https://example.com/a\nb']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                policy.validate({**policy.DEFAULTS, 'booking_url': bad})

    def test_live_reads_are_not_cached_and_preview_never_sends(self):
        from quest_automations import followup_playbook as policy
        live = dict(policy.DEFAULTS)
        with patch.object(frappe, 'get_single', create=True, return_value=types.SimpleNamespace(get=lambda key:live[key])):
            first=policy.current()
            live['instructions']='Use a friendly, brief tone.'
            self.assertNotEqual(first['revision'], policy.current()['revision'])
        frappe.sendmail.reset_mock()
        conn=connection()
        with patch.object(policy.model_bridge, 'resolve', return_value=conn):
            with patch.object(policy.model_bridge, 'generate_followup', return_value={'body':'Preview'}) as generate:
                result=policy.preview(live,'An invented customer wants another time.')
                self.assertFalse(result['sent'])
                self.assertEqual(result['model'],'OpenAI gpt-5.5')
                self.assertIs(generate.call_args.args[0],conn)
                self.assertEqual(generate.call_args.kwargs['guidance'],live['instructions'])
                self.assertEqual(generate.call_args.args[1]['booking_page'],live['booking_url'])
        with patch.object(policy.model_bridge, 'resolve', side_effect=ai_output.SetupNeeded('Choose a model in the AI Command Center (/ai).')), \
                self.assertRaisesRegex(PermissionError, 'AI Command Center'):
            policy.preview(live,'Scenario')
        frappe.sendmail.assert_not_called()
        with patch.object(frappe.session,'user','sales-user@example.com'), self.assertRaises(PermissionError):
            policy.preview(live,'Scenario')

    def test_migrations_preserve_live_scripts_and_saved_policy(self):
        from quest_automations import live_setup
        custom_field_module=types.ModuleType('frappe.custom.doctype.custom_field.custom_field')
        custom_field_module.create_custom_fields=Mock()
        with patch.dict(sys.modules,{'frappe.custom.doctype.custom_field.custom_field':custom_field_module}), patch.object(frappe,'get_single',create=True,return_value=types.SimpleNamespace(get=lambda key:'Live customized value')):
            frappe.db.exists.return_value=True
            frappe.db.set_single_value.reset_mock()
            frappe.get_doc.reset_mock()
            live_setup.seed()
            frappe.db.set_single_value.assert_not_called()
            frappe.get_doc.assert_not_called()

    def test_generation_uses_live_policy_and_saves_its_snapshot(self):
        from contextlib import nullcontext
        from quest_automations import followup_playbook as policy
        doc=types.SimpleNamespace(status='Waiting for ChatGPT',recipient='test@example.com',
            reload=Mock(),save=Mock(),name='test')
        event=types.SimpleNamespace(subject='Synthetic discovery')
        draft={'recommendation':'reschedule','rationale':'They asked to rebook.',
               'subject':'Choose another time','body':'Use the booking page.','evidence':['Event test']}
        live=policy.snapshot({**policy.DEFAULTS,'instructions':'Use short sentences.'})
        with patch.object(frappe,'set_user',create=True), patch.object(frappe,'cache',create=True,
            new=types.SimpleNamespace(lock=lambda *args,**kwargs:nullcontext())), \
            patch.object(frappe,'get_doc',return_value=doc), \
            patch.object(followups,'manager',return_value=MANAGER), patch.object(followups,'manager_email',return_value=MANAGER), \
            patch.object(followups.model_bridge,'resolve',return_value=connection()), \
            patch.object(followups,'meeting_current',return_value=event), \
            patch.object(followups,'recipient_for',return_value=(doc.recipient,None)), \
            patch.object(followups,'context_for',return_value={}), \
            patch.object(policy,'current',return_value=live), \
            patch.object(followups.model_bridge,'generate_followup',return_value=draft) as generate, \
            patch.object(frappe.utils,'get_url',create=True,new=lambda path='':'https://erp.example.com'+path):
            frappe.sendmail.reset_mock()
            followups.generate_draft('test')
            self.assertEqual(doc.notification_queued,1)
            self.assertEqual(doc.status,'Needs review')
            self.assertEqual(doc.model,'OpenAI gpt-5.5')
            self.assertEqual(json.loads(doc.playbook_snapshot),live)
            self.assertEqual(generate.call_args.kwargs['guidance'],'Use short sentences.')
            self.assertEqual(generate.call_args.args[1]['booking_page'],live['booking_url'])
            self.assertEqual(generate.call_args.args[1]['signature'],live['signature'])
            self.assertEqual(frappe.sendmail.call_args.kwargs['recipients'],[MANAGER])

    def test_missing_model_leaves_the_followup_waiting_with_a_setup_notice(self):
        from contextlib import nullcontext
        doc=types.SimpleNamespace(status='Draft failed',recipient='test@example.com',reload=Mock(),save=Mock(),name='test')
        with patch.object(frappe,'set_user',create=True), patch.object(frappe,'cache',create=True,
            new=types.SimpleNamespace(lock=lambda *args,**kwargs:nullcontext())), \
            patch.object(frappe,'get_doc',return_value=doc), \
            patch.object(followups,'manager',return_value=MANAGER), patch.object(followups,'manager_email',return_value=MANAGER), \
            patch.object(followups.model_bridge,'resolve',side_effect=ai_output.SetupNeeded('Choose a model in the AI Command Center (/ai).')), \
            patch.object(followups.model_bridge,'generate_followup') as generate:
            followups.generate_draft('test')
        generate.assert_not_called()
        self.assertEqual(doc.status,'Waiting for ChatGPT')
        self.assertIn('AI Command Center',doc.last_error)

if __name__ == '__main__':
    unittest.main()

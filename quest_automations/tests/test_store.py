"""Stored workflows and runs: HTML in an email body stays as written, and a record that can't be read
stops only itself."""
import json
import time

import frappe
from frappe.tests import IntegrationTestCase

from quest_automations import store
from quest_automations.store import TYPE, Store, put

BODY = '<div style="color:#111; margin:0" class="a b"><p>Hola <a href="https://example.com/?a=1&b=2">aquí</a></p></div>'


def draft():
	return {'schemaVersion': 2, 'name': 'Notify the team', 'triggers': [{'id': 't1', 'kind': 'document_event', 'doctype': 'ToDo', 'event': 'after_insert'}],
		'steps': [{'kind': 'log', 'label': 'Note', 'message': BODY}]}


class TestStore(IntegrationTestCase):
	def setUp(self):
		frappe.set_user('Administrator')
		self.store = Store()
		self.name = 'test-store-' + frappe.generate_hash(length=8)
		put(self.name, 'Workflow', {'id': self.name, '_kind': 'Workflow', 'draft': draft(), 'published': draft(), 'revision': 1,
			'version': 1, 'status': 'paused', 'updated': time.time(), 'run_as': 'Administrator'})

	def run_row(self, suffix, status='queued', due=1.0):
		name = self.name + suffix
		put(name, 'Run', {'id': name, 'workflow_id': self.name, 'version': 1, 'definition': draft(), 'input': {'note': BODY}, 'outputs': {},
			'logs': [], 'cursor': 0, 'status': status, 'due': due, 'created': due, 'event_key': suffix, 'trigger_id': 't1', 'run_as': 'Administrator', 'ancestry': []}, self.name)
		return name

	def tearDown(self):
		# claim() commits
		for name in frappe.get_all(TYPE, {'name': ('like', self.name + '%')}, pluck='name'):
			frappe.db.delete(TYPE, {'name': name})
		frappe.db.commit()

	def test_html_is_kept_as_written_through_a_document_save(self):
		doc = frappe.get_doc(TYPE, self.name)
		doc.secret = 'x' * 20
		doc.save(ignore_permissions=True)
		self.assertEqual(store.load(self.name)['draft']['steps'][0]['message'], BODY)

	def test_the_payload_field_is_one_frappe_does_not_rewrite(self):
		self.assertEqual(frappe.get_meta(TYPE).get_field('payload').fieldtype, 'Code')

	def test_a_damaged_run_is_set_aside_and_the_next_one_goes_out(self):
		damaged = self.run_row('-a', due=1.0)
		frappe.db.set_value(TYPE, damaged, 'payload', '{"id": "x", "body": "<div class="\\&quot;a">"}')
		good = self.run_row('-b', due=2.0)
		self.assertEqual(self.store.workflow(self.name)['recentRuns'], [{'status': 'needs_attention'}, {'status': 'queued'}][::-1]
			if store.names('Run', {'parent_record': self.name})[0] == good else [{'status': 'needs_attention'}, {'status': 'queued'}])
		claimed = self.store.claim()
		self.assertEqual(claimed['id'], good)
		self.assertEqual(claimed['input']['note'], BODY)
		self.assertEqual(frappe.db.get_value(TYPE, damaged, 'status'), 'needs_attention')

	def test_a_damaged_workflow_does_not_hide_the_others(self):
		other = self.name + '-w'
		put(other, 'Workflow', {**store.load(self.name), 'id': other})
		frappe.db.set_value(TYPE, other, 'payload', '{"broken')
		ids = [w['id'] for w in self.store.list()]
		self.assertIn(self.name, ids)
		self.assertNotIn(other, ids)

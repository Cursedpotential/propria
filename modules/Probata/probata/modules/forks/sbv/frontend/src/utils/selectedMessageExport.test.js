import test from 'node:test'
import assert from 'node:assert/strict'
import { recordBelongsToTable, selectedMessageExport, selectedMessagePrintPath } from './selectedMessageExport.js'

test('export retains exact IDs from all previously selected pages and actual table', () => {
  for (const table of ['message', 'sms_raw', 'facebook_raw', 'imessage_raw']) {
    const selected = new Set([table + ':first', table + ':later'])
    assert.deepEqual(selectedMessageExport(table, selected).ids, [...selected])
    assert.equal(selectedMessageExport(table, selected).table, table)
  }
})

test('missing table, unqualified IDs, and mismatching raw table are rejected', () => {
  assert.equal(recordBelongsToTable('message:a', undefined), false)
  assert.throws(() => selectedMessageExport('message', new Set(['sms_raw:a'])))
  assert.throws(() => selectedMessageExport('message', new Set(['a'])))
  assert.throws(() => selectedMessageExport('message', new Set()))
})

test('print opens canonical Workbench route and validates returned export identifier', () => {
  assert.equal(selectedMessagePrintPath('a'.repeat(32)), '/sms/print/' + 'a'.repeat(32))
  assert.throws(() => selectedMessagePrintPath('../wrong'))
})

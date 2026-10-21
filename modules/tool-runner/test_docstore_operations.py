"""Test direct sync/index menu entries against synthetic copies of the native capability contract.

Inputs: mocked capabilities/query responses. Outputs: schema, scope and no-write assertions.
Effects: no production calls, indexing, memory changes, permission changes or network requests.
"""
import asyncio
import copy
import json
import unittest

from starlette.exceptions import HTTPException
import docstore_operations as ops

TOOLS = [
    {'name': 'docstore-capabilities', 'annotations': {'readOnlyHint': True}},
    {'name': 'docstore-query', 'annotations': {'readOnlyHint': False}},
]
SCHEMA = {'type': 'object', 'properties': {'paths': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1}},
          'required': ['paths'], 'additionalProperties': False}


class NativeFixture:
    """Provide synthetic source metadata and record exact forwarding calls, without side effects."""
    def __init__(self):
        self.calls = []
        self.fail_group = None
        self.fail_operation = None
        self.invalid_schema = False
        self.wrong_identity = False
        self.operations = {
            'docstore_index_plan': {'group': 'index', 'read_only': True, 'description': 'Plan selected paths without indexing or store writes.'},
            'docstore_index_full': {'group': 'index', 'read_only': False, 'description': 'Run selected documentation indexing; existing index guards still apply.'},
            'docstore_memory_remember': {'group': 'memory', 'read_only': False, 'description': 'Remember a governed Docstore claim; not a Memsearch journal write.'},
        }

    async def __call__(self, name, arguments):
        """Return source-shaped metadata or echo one intended execution for assertions."""
        self.calls.append((name, copy.deepcopy(arguments)))
        if name == 'docstore-query':
            return {'content': [{'type': 'text', 'text': 'exact native receipt'}], 'isError': False}
        if name != 'docstore-capabilities':
            raise AssertionError('An undiscovered wrapper was called.')
        if not arguments:
            result = {'groups': ['index', 'memory'], 'operation_count': 3}
        elif 'group' in arguments:
            group = arguments['group']
            if group == self.fail_group:
                raise ConnectionError('Synthetic offline source')
            result = {'group': group, 'operations': [dict(meta, operation=op) for op, meta in self.operations.items() if meta['group'] == group]}
        else:
            operation = arguments['operation']
            if operation == self.fail_operation:
                raise ConnectionError('Synthetic missing schema')
            if operation not in self.operations:
                return {'isError': True, 'content': [{'type': 'text', 'text': 'unknown operation'}]}
            result = dict(self.operations[operation], operation=operation, input_schema=copy.deepcopy(SCHEMA), invoke='docstore_query')
            if self.invalid_schema:
                result['input_schema'] = {'type': 'invented-type'}
            if self.wrong_identity:
                result['operation'] = 'docstore_index_other'
        return {'content': [{'type': 'text', 'text': json.dumps(result)}], 'isError': False}


class OperationTests(unittest.IsolatedAsyncioTestCase):
    """Enforce full human access while keeping schema loading selective for agents."""
    async def asyncSetUp(self):
        self.native = NativeFixture()

    async def test_discovery_exposes_each_process_and_original_description_without_schemas(self):
        result = await ops.discover(self.native, TOOLS)
        self.assertEqual(len(result['tools']), 3)
        self.assertEqual(result['warnings'], [])
        self.assertFalse(any('operation' in a for _, a in self.native.calls))
        self.assertFalse(any(n == 'docstore-query' for n, _ in self.native.calls))
        for row in result['tools']:
            self.assertNotIn('inputSchema', row)
            self.assertEqual(row['description'], self.native.operations[row['_operation']]['description'])
        plan = next(t for t in result['tools'] if t['_operation'] == 'docstore_index_plan')
        self.assertIn('Sync / indexing:', plan['title'])
        self.assertTrue(plan['annotations']['readOnlyHint'])

    async def test_human_menu_resolves_all_input_forms_without_running_a_process(self):
        result = await ops.human_catalog(self.native, TOOLS)
        self.assertEqual(len(result['tools']), 3)
        self.assertEqual(result['warnings'], [])
        self.assertTrue(all('inputSchema' in t and not t['_schema_pending'] for t in result['tools']))
        self.assertEqual(sum('operation' in a for _, a in self.native.calls), 3)
        self.assertFalse(any(n == 'docstore-query' for n, _ in self.native.calls))

    async def test_inspect_fetches_only_the_exact_selected_schema(self):
        result = await ops.inspect(self.native, TOOLS, ops.PREFIX + 'docstore_index_plan')
        self.assertEqual(result['inputSchema'], SCHEMA)
        self.assertEqual(self.native.calls, [('docstore-capabilities', {'operation': 'docstore_index_plan'})])

    async def test_read_operation_keeps_native_read_mode_and_receipt(self):
        receipt = await ops.invoke(self.native, TOOLS, ops.PREFIX + 'docstore_index_plan', {'paths': ['docs/example.md']}, read_only=True)
        self.assertEqual(receipt['content'][0]['text'], 'exact native receipt')
        self.assertEqual(self.native.calls[-1], ('docstore-query', {'operation': 'docstore_index_plan', 'arguments': {'paths': ['docs/example.md']}, 'mode': 'read'}))

    async def test_sync_write_requires_confirmation_and_is_forwarded_once(self):
        with self.assertRaises(HTTPException) as caught:
            await ops.invoke(self.native, TOOLS, ops.PREFIX + 'docstore_index_full', {'paths': ['docs/example.md']})
        self.assertEqual(caught.exception.status_code, 409)
        self.assertFalse(any(n == 'docstore-query' for n, _ in self.native.calls))
        await ops.invoke(self.native, TOOLS, ops.PREFIX + 'docstore_index_full', {'paths': ['docs/example.md']}, confirmed=True)
        self.assertEqual(sum(n == 'docstore-query' for n, _ in self.native.calls), 1)
        self.assertEqual(self.native.calls[-1][1]['mode'], 'write')

    async def test_read_route_never_runs_a_write_even_with_confirmed_true(self):
        with self.assertRaises(HTTPException) as caught:
            await ops.invoke(self.native, TOOLS, ops.PREFIX + 'docstore_index_full', {'paths': ['docs/example.md']}, read_only=True, confirmed=True)
        self.assertEqual(caught.exception.status_code, 409)
        self.assertFalse(any(n == 'docstore-query' for n, _ in self.native.calls))

    async def test_schema_is_rechecked_before_each_execution(self):
        await ops.inspect(self.native, TOOLS, ops.PREFIX + 'docstore_index_plan')
        self.native.operations['docstore_index_plan']['read_only'] = False
        with self.assertRaises(HTTPException):
            await ops.invoke(self.native, TOOLS, ops.PREFIX + 'docstore_index_plan', {'paths': ['docs/example.md']}, read_only=True)
        self.assertFalse(any(n == 'docstore-query' for n, _ in self.native.calls))

    async def test_wrong_operation_or_schema_never_executes(self):
        for mode in ('wrong_identity', 'invalid_schema'):
            fixture = NativeFixture()
            setattr(fixture, mode, True)
            with self.assertRaises(HTTPException) as caught:
                await ops.invoke(fixture, TOOLS, ops.PREFIX + 'docstore_index_plan', {'paths': ['docs/example.md']}, confirmed=True)
            self.assertEqual(caught.exception.status_code, 502)
            self.assertFalse(any(n == 'docstore-query' for n, _ in fixture.calls))

    async def test_bad_arguments_do_not_execute(self):
        for args in ({}, {'paths': []}, {'paths': ['x'], 'operation': 'docstore_index_full'}):
            with self.assertRaises(HTTPException) as caught:
                await ops.invoke(self.native, TOOLS, ops.PREFIX + 'docstore_index_plan', args, confirmed=True)
            self.assertEqual(caught.exception.status_code, 422)
        self.assertFalse(any(n == 'docstore-query' for n, _ in self.native.calls))

    async def test_missing_group_is_explicit_partial_coverage(self):
        self.native.fail_group = 'index'
        result = await ops.discover(self.native, TOOLS)
        self.assertEqual(len(result['tools']), 1)
        self.assertEqual(result['warnings'][0]['group'], 'index')
        self.assertEqual(result['warnings'][0]['state'], 'unavailable')

    async def test_unavailable_schema_remains_visible_but_not_executable(self):
        self.native.fail_operation = 'docstore_index_full'
        result = await ops.human_catalog(self.native, TOOLS)
        unavailable = next(t for t in result['tools'] if t['_operation'] == 'docstore_index_full')
        self.assertTrue(unavailable['_schema_pending'])
        self.assertIn('cannot run', unavailable['_unavailable_reason'])
        self.assertNotIn('inputSchema', unavailable)
        self.assertEqual(result['warnings'][0]['operation'], 'docstore_index_full')

    async def test_missing_or_ambiguous_wrappers_never_use_a_fallback(self):
        for tools in (TOOLS[:1], TOOLS + [copy.deepcopy(TOOLS[0])]):
            with self.assertRaises(HTTPException):
                await ops.discover(self.native, tools)
        self.assertEqual(self.native.calls, [])

    async def test_metadata_response_errors_are_not_clean_empty_catalogs(self):
        async def fail(name, arguments):
            return {'isError': True, 'structuredContent': {'groups': []}}
        with self.assertRaises(HTTPException) as caught:
            await ops.discover(fail, TOOLS)
        self.assertEqual(caught.exception.status_code, 503)

    async def test_unsupported_identity_and_arbitrary_destination_rejected(self):
        for name in (ops.PREFIX + '../../admin', ops.PREFIX + 'delete_everything', 'https://example.invalid'):
            with self.assertRaises(HTTPException):
                await ops.inspect(self.native, TOOLS, name)
        self.assertEqual(self.native.calls, [])

    async def test_schema_resolution_cannot_fetch_external_urls(self):
        async def ref_schema(name, args):
            if 'operation' in args:
                return {'operation': args['operation'], 'group': 'index', 'description': 'Source schema uses unsupported remote reference.', 'read_only': True,
                        'input_schema': {'$ref': 'https://example.invalid/private-schema'}, 'invoke': 'docstore_query'}
            return await self.native(name, args)
        with self.assertRaises(HTTPException) as caught:
            await ops.invoke(ref_schema, TOOLS, ops.PREFIX + 'docstore_index_plan', {})
        self.assertEqual(caught.exception.status_code, 422)
        self.assertFalse(any(n == 'docstore-query' for n, _ in self.native.calls))

    async def test_native_tool_errors_are_preserved_and_never_retried(self):
        calls = []
        async def failed_write(name, args):
            if name == 'docstore-query':
                calls.append(name)
                return {'isError': True, 'content': [{'type': 'text', 'text': 'Native write guard rejected this run.'}]}
            return await self.native(name, args)
        response = await ops.invoke(failed_write, TOOLS, ops.PREFIX + 'docstore_index_full', {'paths': ['docs/example.md']}, confirmed=True)
        self.assertTrue(response['isError'])
        self.assertEqual(len(calls), 1)


if __name__ == '__main__':
    unittest.main()

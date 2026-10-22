"""Verify bounded publication orchestration without catalog or provider operations.

Inputs: installed Temporal SDK and mocked Activity results. Outputs: unittest assertions.
Effects: none. Choose for publication gate/order regressions; parser tests cover inventory bytes.
Byline: Codex GPT-6, 2026-10-06.
"""
from types import SimpleNamespace
import asyncio
import json
from pathlib import Path
import threading
import time
import unittest
from unittest.mock import AsyncMock, patch

import inventory_refresh_20261006 as refresh


class PublicationTests(unittest.IsolatedAsyncioTestCase):
    """Check Activity boundaries and gate behavior using mocks; no inputs or external effects; output assertions."""

    async def test_held_preparation_never_publishes(self):
        """Prove a held gate stops before export; inputs mocked gate, output assertions, no I/O; choose gate regression."""
        execute = AsyncMock(return_value={'held':True,'receipt':'held.json'})
        with patch.object(refresh.workflow,'info',return_value=SimpleNamespace(run_id='fixture-run')), \
             patch.object(refresh.workflow,'execute_activity',execute):
            result = await refresh.Publish().run({'config':'fixture-config','coverage':'coverage.json'})
        self.assertTrue(result['publication']['held'])
        execute.assert_awaited_once()
        self.assertEqual(execute.await_args.args[0],'casebible_inventory_publication_prepare_v1')

    async def test_preparation_failure_never_publishes(self):
        """Prove stale/invalid coverage errors stop all stages; inputs mocked error, output assertions, no I/O; choose fail-closed regression."""
        execute = AsyncMock(side_effect=RuntimeError('Inventory source changed'))
        with patch.object(refresh.workflow,'info',return_value=SimpleNamespace(run_id='fixture-run')), \
             patch.object(refresh.workflow,'execute_activity',execute):
            with self.assertRaisesRegex(RuntimeError,'Inventory source changed'):
                await refresh.Publish().run({'config':'fixture-config','coverage':'coverage.json'})
        execute.assert_awaited_once()

    async def test_five_serial_stages_use_retained_coverage(self):
        """Verify preparation then exactly five stages without listings; inputs mocked references, output assertions, no I/O; choose order regression."""
        prepared = {'held':False,'path':'fixture-publication','generation':'fixture-generation','config':'fixture-config'}
        execute = AsyncMock(side_effect=[prepared,*[{'stage':stage} for stage in refresh.STAGES]])
        with patch.object(refresh.workflow,'info',return_value=SimpleNamespace(run_id='fixture-run')), \
             patch.object(refresh.workflow,'execute_activity',execute):
            result = await refresh.Publish().run({'config':'fixture-config','coverage':'coverage.json'})
        names = [call.args[0] for call in execute.await_args_list]
        self.assertEqual(names,['casebible_inventory_publication_prepare_v1',
                                *['casebible_lake_'+stage+'_v1' for stage in refresh.STAGES]])
        self.assertEqual(execute.await_args_list[0].args[1]['coverage']['receipt'],'coverage.json')
        self.assertEqual([item['stage'] for item in result['publication']],list(refresh.STAGES))
        self.assertTrue(all(call.kwargs['retry_policy'].maximum_attempts == 1 for call in execute.await_args_list))

    async def test_b2_refresh_retains_r2_without_listing_or_loading_it(self):
        """Check bounded B2 refresh; inputs mocked receipts, output Activity sequence assertions, no I/O; choose preservation refresh regression."""
        r2 = {'provider':'r2','bucket':'fixture','status':'complete','generation_id':'retained-generation'}
        execute = AsyncMock(side_effect=[{'ok':True,'buckets':['fixture']},{'results':[r2]},
                                         {'provider':'b2','bucket':'salem-data'},
                                         {'provider':'b2','bucket':'salem-data','generation_id':'new-b2'},
                                         {'verified':True,'receipt':'new-coverage.json'}])
        with patch.object(refresh.workflow,'info',return_value=SimpleNamespace(run_id='fixture-run')), \
             patch.object(refresh.workflow,'execute_activity',execute):
            result = await refresh.Refresh().run({'config':'fixture-config','reuse_coverage':'old-coverage.json',
                                                  'capture_first':True,'publish':False})
        self.assertEqual([call.args[0] for call in execute.await_args_list],
            ['casebible_inventory_discover_v1','casebible_inventory_retain_r2_v1','casebible_inventory_list_v1',
             'casebible_inventory_load_v1','casebible_inventory_coverage_v1'])
        self.assertEqual(execute.await_args_list[2].args[1]['provider'],'b2')
        self.assertEqual(execute.await_args_list[-1].args[1]['results'][0],r2)
        self.assertEqual(result['publication'],'not_requested')

    async def test_retained_r2_requires_verified_matching_complete_scopes(self):
        """Reject unverified or mismatched retained scopes; inputs mocked coverage, output assertions, no I/O; choose retained receipt validation."""
        base={'verified':True,'results':[{'provider':'r2','bucket':'fixture','status':'empty','listed_at':'original-time'}]}
        candidates=[base,dict(base,verified=False),dict(base,results=[]),
                    dict(base,results=[{'provider':'r2','bucket':'fixture','status':'partial'}])]
        for index,prior in enumerate(candidates):
            with patch.object(refresh,'context',return_value=({},Path('fixture-work'))), \
                 patch.object(Path,'read_text',return_value=json.dumps(prior)), \
                 patch.object(refresh.loader,'digest',return_value=('source-hash',123)), \
                 patch.object(refresh,'save'):
                args={'coverage':'old-coverage.json','discovery':{'ok':True,'buckets':['fixture']}}
                if index:
                    with self.assertRaises(ValueError):
                        await refresh.retain_r2(args)
                else:
                    value=await refresh.retain_r2(args)
                    self.assertEqual(value['results'][0]['listed_at'],'original-time')

    async def test_threaded_catalog_work_heartbeats(self):
        """Keep long blocking reads alive; inputs short blocking fixture, output heartbeat/result assertions, no I/O; choose timeout regression."""
        with patch.object(refresh.activity,'heartbeat') as heartbeat:
            result=await refresh.threaded_io(lambda: (time.sleep(0.03),42)[1],heartbeat_seconds=0.005)
        self.assertEqual(result,42)
        self.assertGreater(heartbeat.call_count,1)

    async def test_threaded_cancellation_targets_only_owned_activity(self):
        """Cancel only tagged Activity sessions; inputs mocked thread/database, output scope assertions, no external effects; choose cancellation regression."""
        released=threading.Event()
        def cancel(sql):
            """Release the fixture thread; input cancellation SQL, output empty result, local Event effect; use only in this test."""
            released.set()
            return ''
        with patch.object(refresh.activity,'heartbeat'), \
             patch.object(refresh.activity,'info',return_value=SimpleNamespace(workflow_run_id='owned-run',activity_id='owned-activity')), \
             patch.object(refresh,'pg',side_effect=cancel) as pg:
            task=asyncio.create_task(refresh.threaded_io(lambda:released.wait(2),heartbeat_seconds=0.005))
            await asyncio.sleep(0.01)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):await task
        self.assertIn("application_name='cbinv:owned-run:owned-activity'",pg.call_args.args[0])


    async def test_registry_only_never_lists_or_publishes(self):
        """Check standalone metadata repair; inputs mocked update, output one Activity assertion, no I/O; choose repair isolation regression."""
        execute = AsyncMock(return_value={'changed_rows':6})
        with patch.object(refresh.workflow,'info',return_value=SimpleNamespace(run_id='fixture-run')), patch.object(refresh.workflow,'execute_activity',execute):
            result = await refresh.Refresh().run({'config':'fixture-config','registry_only':True})
        execute.assert_awaited_once()
        self.assertEqual(execute.await_args.args[0],'casebible_inventory_registry_freshness_v1')
        self.assertEqual(result['registry']['changed_rows'],6)


class DriveCoverageTests(unittest.TestCase):
    """Check optional D receipt contracts; inputs mocked catalog JSON, outputs assertions, no effects; choose coverage regressions. Byline: Codex GPT-6 2026-10-06."""

    def selected(self, status='complete'):
        """Build a selected receipt fixture; input status, output metadata dictionary, no effects; choose complete/empty/legacy tests."""
        empty = status == 'empty'
        return {'drive':'D:','listed_at':'2026-10-07T03:00:00Z','generation_id':'fixture-generation',
                'status':status,'scope':'whole_drive_metadata','object_count':0 if empty else 2,
                'object_bytes':0 if empty else 12,'raw_sha256':'a'*64,'raw_bytes':0 if empty else 100,
                'receipt':{'native_receipt':{'policy':{'root_exclusions':['excluded']}}},
                'actual_objects':0 if empty else 2,'actual_bytes':0 if empty else 12,'error_count':0}

    def test_absent_drive_metadata_is_unavailable(self):
        """Avoid inventing coverage without views; input absent relations, output unavailable assertion, no I/O; choose optional-install regression."""
        with patch.object(refresh,'pg',return_value=json.dumps({'receipts':False,'selected':False,'objects':False})) as pg:
            result=refresh.local_drive_coverage()
        self.assertEqual(result['status'],'unavailable')
        self.assertEqual(result['generations'],[])
        pg.assert_called_once()

    def test_unreceipted_row_dates_stay_legacy(self):
        """Preserve old dates without completeness inference; inputs legacy observation, output explicit unverified coverage, no I/O; choose fallback regression."""
        row={'drive':'D:','listed_at':'2026-10-02T10:00:00Z','status':'legacy_unverified','object_count':2}
        with patch.object(refresh,'pg',side_effect=[json.dumps({'receipts':False,'selected':False,'objects':True}),json.dumps([row])]):
            result=refresh.local_drive_coverage()
        self.assertEqual(result['status'],'legacy_unverified')
        self.assertEqual(result['generations'][0]['listed_at'],row['listed_at'])
        self.assertFalse(result['receipt_view_available'])

    def test_complete_empty_and_receipted_legacy(self):
        """Retain exact complete/empty/legacy evidence; inputs selected receipt fixtures, output status/count/root-proof assertions, no I/O; choose selection regression."""
        for status in ('complete','empty','legacy_unverified'):
            row=self.selected(status)
            if status=='legacy_unverified':row.update(raw_sha256=None,raw_bytes=None)
            with self.subTest(status=status),patch.object(refresh,'pg',side_effect=[json.dumps({'receipts':True,'selected':True,'objects':True}),json.dumps([row]),'0']):
                result=refresh.local_drive_coverage()
            self.assertEqual(result['status'],'legacy_unverified' if status=='legacy_unverified' else 'verified')
            self.assertEqual(result['generations'],[row])
            self.assertTrue(result['metadata_only'])

    def test_invalid_receipt_or_current_projection_fails(self):
        """Reject partial, malformed, scoped or mismatched selections; inputs invalid receipts, output failures, no I/O; choose fail-closed regression."""
        updates=[{'status':'partial'},{'status':'failed'},{'scope':'subdirectory'},
                 {'raw_sha256':None},{'actual_objects':3},{'actual_bytes':13},{'error_count':1},
                 {'status':'empty'},{'receipt':None}]
        for update in updates:
            row=dict(self.selected(),**update)
            with self.subTest(update=update),patch.object(refresh,'pg',side_effect=[json.dumps({'receipts':True,'selected':True,'objects':True}),json.dumps([row])]):
                with self.assertRaises(ValueError):refresh.local_drive_coverage()

    def test_inconsistent_relations_or_stray_current_rows_fail(self):
        """Reject broken D projection contracts; inputs missing ledger or stray metadata, output failures, no I/O; choose schema/currentness regression."""
        with patch.object(refresh,'pg',return_value=json.dumps({'receipts':False,'selected':True,'objects':True})):
            with self.assertRaises(ValueError):refresh.local_drive_coverage()
        with patch.object(refresh,'pg',side_effect=[json.dumps({'receipts':True,'selected':True,'objects':True}),json.dumps([self.selected()]),'1']):
            with self.assertRaises(ValueError):refresh.local_drive_coverage()


class DrivePublicationTests(unittest.IsolatedAsyncioTestCase):
    """Check D provenance through publication; inputs mocked prepared artifacts, outputs assertions, no external effects; choose schema/final guard regressions. Byline: Codex GPT-6 2026-10-06."""

    async def test_drive_generation_change_stops_before_finalizer(self):
        """Catch receipt-only changes even with identical data fingerprints; input old/new generations, output stopped finalization, no I/O; choose empty-generation race regression."""
        source={'relations':{'fixture':'unchanged'},'local_drive_coverage':{'generation':'old'}}
        with patch.object(refresh,'config',return_value={}),patch.object(Path,'read_text',return_value=json.dumps(source)),patch.object(refresh,'threaded_io',AsyncMock(side_effect=[source['relations'],{'generation':'new'}])),patch.object(refresh,'command',AsyncMock()) as command:
            with self.assertRaisesRegex(RuntimeError,'Drive receipt generation changed'):
                await refresh.lake_stage({'config':'fixture','path':'fixture-pub'},'finalize')
        command.assert_not_awaited()

    async def test_schema_carries_optional_drive_coverage(self):
        """Carry exact D root receipts into schema provenance; input mocked source coverage, output schema assertion, no I/O; choose published coverage regression."""
        source={'local_drive_coverage':{'status':'legacy_unverified','generations':[{'listed_at':'old-observation'}]}}
        with patch.object(refresh,'config',return_value={'catalog_volume':'fixture-volume'}),patch.object(refresh.loader,'catalog_container',return_value='fixture-pg'),patch.object(refresh,'command',AsyncMock(return_value={'exit_code':0})),patch.object(Path,'exists',return_value=True),patch.object(Path,'read_text',side_effect=[json.dumps({'tables':[]}),json.dumps(source)]),patch.object(Path,'write_text') as write:
            result=await refresh.lake_stage({'config':'fixture','path':'fixture-pub','generation':'fixture-gen'},'schema')
        self.assertEqual(json.loads(write.call_args.args[0])['inventory_source']['local_drive_coverage'],source['local_drive_coverage'])
        self.assertEqual(result['stage'],'schema')


if __name__ == '__main__':
    unittest.main()

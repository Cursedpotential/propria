"""Focused tests for source-backed custom tool discovery in the Case Vault wiki.

Inputs: temporary allowlisted Consignatio source trees with synthetic declarations.
Outputs: assertions for safe AST discovery, contracts, names, hashes and root boundaries.
Effects: temporary filesystem writes only; no application imports, registry calls or remote access.
Choose when changing generate_wiki_inventory.py discovery behavior.
Byline: Codex · GPT-6 Luna · 2026-10-06.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import generate_wiki_inventory as inventory


def _write_source(root: Path, relative: str, source: str) -> Path:
    """Write a synthetic source file under a fixture root for isolated AST tests.

    Inputs: fixture root, relative source path and Python text. Output: written source path.
    Effects: temporary fixture write only. Choose for scanner tests without touching project code.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding='utf-8')
    return path


def test_discovers_temporal_mcp_and_cli_contracts_with_hash_locators(tmp_path: Path) -> None:
    """Resolve literal Temporal names and retain callable docs and source evidence.

    Inputs: bounded synthetic roots. Output: inventory declarations and provenance assertions.
    Effects: temporary fixture writes only. Choose to prove extraction does not require imports.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    project = tmp_path / 'project'
    tools = _write_source(project, 'modules/Consignatio/casebible/tools/demo.py', '''
import argparse
from temporalio import activity, workflow
ACTIVITY_NAME = "activity.literal.v1"
TOOL_NAME = "mcp.literal"

@activity.defn(name=ACTIVITY_NAME)
def run_stage(record_id: str, retries: int = 2) -> dict:
    """Run the synthetic stage.

    Inputs: record id and bounded retry count.
    Outputs: stage receipt.
    Side effects: writes only to the in-memory test fixture.
    Choose when the activity sibling is not available.
    """
    return {}

@workflow.defn(name="workflow.literal.v1")
class DemoWorkflow:
    @workflow.run
    async def run(self, request_id: str) -> str:
        """Coordinate the demo workflow.

        Inputs: request id.
        Outputs: workflow result.
        Side effects: schedules the demo Activity.
        Choose for the full workflow path.
        """

def _activity_defn(name):
    """Synthetic decorator factory for exercising the documented wrapper form."""
    return None

@_activity_defn("activity.wrapped.v1")
def wrapped_stage() -> None:
    """Run one wrapped Activity."""

tool("mcp.explicit", "Explicit native tool catalog entry.")

@activity.defn(name=dynamic_activity_name())
def unresolved_stage() -> None:
    """Leave computed registration names visible as unresolved."""

@mcp.tool(name=TOOL_NAME)
def lookup(key: str) -> str:
    """Look up one declared value."""

def main() -> None:
    """Run the demo CLI.

    Inputs: --key value.
    Outputs: printed result.
    Side effects: none.
    Choose for a human one-shot lookup.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--key", required=True, help="Lookup key")

if __name__ == "__main__":
    main()
''')
    _write_source(project, 'modules/Consignatio/Intake/backend/src/casebible_index/worker.py', '''
from temporalio import activity, workflow
DISCOVER = "casebible.discover.v1"
@activity.defn(name=DISCOVER)
async def discover() -> str:
    """Discover source records.

    Inputs: none.
    Outputs: source references.
    Side effects: read-only source listing.
    Choose before extraction.
    """
    return ""

@workflow.defn(name="CaseBibleDiscover")
async def discover_workflow() -> None:
    """Coordinate discovery.

    Inputs: workflow request.
    Outputs: discovery result.
    Side effects: schedules the discovery Activity.
    Choose for full discovery orchestration.
    """
''')
    _write_source(project, 'modules/Probata/probata/not_allowed.py', '''
from temporalio import activity
@activity.defn(name="must.not.be.scanned")
def excluded(): """Outside the allowlist."""
''')

    result = inventory.consignatio_inventory(project)
    activity = next(row for row in result['temporal_activities'] if row['name'] == 'activity.literal.v1')
    assert activity['name_resolution'] == 'module literal constant'
    assert activity['signature'] == 'def run_stage(record_id: str, retries: int=2)'
    assert activity['summary'] == 'Run the synthetic stage.'
    assert activity['inputs'] == 'record id and bounded retry count.'
    assert activity['outputs'] == 'stage receipt.'
    assert activity['effects'] == 'writes only to the in-memory test fixture.'
    assert activity['choose'] == 'when the activity sibling is not available.'
    assert activity['source']['path'] == 'modules/Consignatio/casebible/tools/demo.py'
    assert activity['source']['line'] == 8
    assert activity['source']['sha256'] == hashlib.sha256(tools.read_bytes()).hexdigest()
    assert [row['name'] for row in result['temporal_workflows']] == ['workflow.literal.v1', 'CaseBibleDiscover']
    assert next(row for row in result['temporal_workflows'] if row['name'] == 'workflow.literal.v1')['signature'] == 'async def DemoWorkflow.run(self, request_id: str)'
    assert {row['name'] for row in result['temporal_activities']} == {'activity.literal.v1', 'activity.wrapped.v1', 'casebible.discover.v1'}
    assert {row['name'] for row in result['mcp_tools']} == {'mcp.literal', 'mcp.explicit'}
    assert len(result['unresolved_declarations']) == 1
    assert result['unresolved_declarations'][0]['name'] == 'UNRESOLVED: dynamic_activity_name()'
    cli = next(row for row in result['human_commands'] if row['name'].endswith('/demo.py'))
    assert cli['flags'] == ['--key']
    assert cli['source']['line'] == 48
    assert all('not_allowed.py' not in row['source']['path'] for category in
               ('mcp_tools', 'temporal_activities', 'temporal_workflows', 'human_commands')
               for row in result[category])


def test_expands_literal_factory_registrations_and_preserves_handler_contract(tmp_path: Path) -> None:
    """Discover literal loop registrations and direct workflow factory calls by AST only.

    Inputs: synthetic source with seven literal stages and registration factories. Outputs: named rows and provenance.
    Effects: temporary fixture writes only; app code is never imported or executed.
    Choose to cover Temporal SDK registration styles beyond decorators.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    project = tmp_path / 'project'
    source = _write_source(project, 'modules/Consignatio/casebible/tools/factory.py', '''
from temporalio import activity, workflow
STAGES = ('one', 'two', 'three', 'four', 'five', 'six', 'seven')

async def stage_handler(args: dict) -> dict:
    """Run one underlying verification stage.

    Inputs: stage arguments.
    Outputs: stage receipt.
    Side effects: performs the stage's documented operation.
    Choose for the verification worker's stage dispatch.
    """
    return {}

class VerificationWorkflow:
    async def run(self, config_path: str) -> list[dict]:
        """Coordinate the seven verification stages.

        Inputs: config path.
        Outputs: stage receipts.
        Side effects: schedules the registered Activities.
        Choose for a complete verification batch.
        """
        return []

def register_all():
    for stage in STAGES:
        async def wrapped(args):
            """Dispatch one named verification Activity.

            Inputs: stage arguments.
            Outputs: one stage receipt.
            Side effects: dispatches to the stage handler.
            Choose for the registered verification stage.
            """
            return await stage_handler(args)
        activity.defn(name='verify_' + stage)(wrapped)
    workflow.defn(name='VerificationBatch')(VerificationWorkflow)
''')

    result = inventory.consignatio_inventory(project)

    activities = [row for row in result['temporal_activities'] if row['source']['path'].endswith('factory.py')]
    assert {row['name'] for row in activities} == {f'verify_{stage}' for stage in
        ('one', 'two', 'three', 'four', 'five', 'six', 'seven')}
    assert len(activities) == 7
    assert all(row['summary'] == 'Dispatch one named verification Activity.' for row in activities)
    assert all(row['handler_contract']['summary'] == 'Run one underlying verification stage.' for row in activities)
    assert all(row['handler_contract']['source']['sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()
               for row in activities)
    assert all(row['registration_source']['line'] > 0 for row in activities)
    workflow = next(row for row in result['temporal_workflows'] if row['name'] == 'VerificationBatch')
    assert workflow['summary'] == 'Coordinate the seven verification stages.'
    assert workflow['source']['sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()


def test_nonliteral_factory_registrations_are_explicitly_unresolved(tmp_path: Path) -> None:
    """Report names derived from dynamic loops or expressions rather than dropping registrations.

    Inputs: synthetic dynamic-loop source. Output: explicit unresolved Activity registration rows.
    Effects: temporary fixture writes only; source is parsed, never evaluated.
    Choose to guard the inventory against silent false-zero results.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    project = tmp_path / 'project'
    _write_source(project, 'modules/Consignatio/casebible/tools/dynamic_factory.py', '''
from temporalio import activity
def wrapped():
    """Run a dynamically named synthetic Activity."""
    pass
def register(names, prefix):
    for stage in names:
        activity.defn(name=prefix + stage)(wrapped)
    activity.defn(name=build_name())(wrapped)
''')

    result = inventory.consignatio_inventory(project)

    assert result['temporal_activities'] == []
    assert len(result['unresolved_declarations']) == 2
    assert {row['name'] for row in result['unresolved_declarations']} == {
        'UNRESOLVED: prefix + stage', 'UNRESOLVED: build_name()'}
    assert all(row['category'] == 'unresolved_temporal_activity' for row in result['unresolved_declarations'])
    assert all(row['source']['sha256'] for row in result['unresolved_declarations'])
    assert all(row['registration_source']['line'] > 0 for row in result['unresolved_declarations'])


def test_plugin_inventory_contract_is_unchanged_and_roots_are_fixed(tmp_path: Path) -> None:
    """Keep marketplace plugin results separate and prove scanning stays in two fixed roots.

    Inputs: tiny plugin and synthetic Propria trees. Outputs: plugin contract and root assertions.
    Effects: temporary fixture writes only. Choose to detect accidental broad-monorepo discovery.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    project = tmp_path / 'project'
    _write_source(project, 'modules/Consignatio/casebible/tools/helper.py', 'def helper(): pass\n')
    _write_source(project, 'modules/Consignatio/Intake/backend/src/casebible_index/helper.py', 'def helper(): pass\n')
    _write_source(project, 'modules/OtherProduct/tools/extra.py', 'def main(): pass\n')
    plugin_root = tmp_path / 'marketplace'
    plugin = _write_source(plugin_root, 'plugins/sample/scripts/cli.py', '''
import argparse
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample")
if __name__ == "__main__": main()
''')
    result = inventory.consignatio_inventory(project)
    assert result['source_roots'] == list(inventory.CONSIGNATIO_SOURCE_ROOTS)
    assert result['human_commands'] == []

    existing_contract = inventory.plugin_inventory(plugin_root,
        {'name': 'sample', 'source': 'plugins/sample', 'version': '1', 'description': 'sample'}, {})
    assert existing_contract['name'] == 'sample'
    assert existing_contract['scripts'][0]['source']['sha256'] == hashlib.sha256(plugin.read_bytes()).hexdigest()
    assert 'temporal_activities' not in existing_contract


def test_inventory_only_refresh_preserves_sibling_wiki_pages(tmp_path: Path, monkeypatch) -> None:
    """Regenerate only the three existing inventory artifacts in a synthetic wiki folder.

    Inputs: fixture marketplace, bounded source root and output wiki folder. Output: generated JSON/CSV/index.
    Effects: temporary fixture writes only; live registry and external workspace are not accessed.
    Choose when updating inventory data without refreshing sibling wiki pages.
    Byline: Codex · GPT-6 Luna · 2026-10-06.
    """
    project = tmp_path / 'project'
    _write_source(project, 'modules/Consignatio/casebible/tools/worker.py', '''
import argparse
from temporalio import activity
@activity.defn(name="fixture.activity")
def run_fixture() -> None:
    """Run the fixture Activity.

    Inputs: no arguments.
    Outputs: no value.
    Side effects: none.
    Choose for isolated validation.
    """

def main() -> None:
    """Run the synthetic human command.

    Inputs: --fixture value.
    Outputs: one fixture response.
    Side effects: none.
    Choose for this test only.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture")

if __name__ == "__main__":
    main()
''')
    _write_source(project, 'modules/Consignatio/Intake/backend/src/casebible_index/placeholder.py', '"""No declarations."""\n')
    marketplace = tmp_path / 'marketplace'
    registration = marketplace / '.claude-plugin' / 'marketplace.json'
    registration.parent.mkdir(parents=True)
    registration.write_text(json.dumps({'plugins': []}), encoding='utf-8')
    output = tmp_path / 'wiki'
    preserved = output / 'contextforge-tools.md'
    preserved.parent.mkdir(parents=True)
    preserved.write_text('keep this sibling page', encoding='utf-8')
    monkeypatch.setattr(sys, 'argv', ['generate_wiki_inventory.py', '--marketplace', str(marketplace),
        '--consignatio-root', str(project), '--output', str(output), '--inventory-only'])

    inventory.main()

    data = json.loads((output / 'assets/tool-inventory.json').read_text(encoding='utf-8'))
    assert [row['name'] for row in data['consignatio']['temporal_activities']] == ['fixture.activity']
    commands = (output / 'assets/human-commands.csv').read_text(encoding='utf-8')
    assert 'Consignatio,python_cli,' in commands
    assert preserved.read_text(encoding='utf-8') == 'keep this sibling page'
    assert not (output / 'plugins/sample.md').exists()

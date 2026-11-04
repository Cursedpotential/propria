import duckdb, json, pathlib
base = pathlib.Path('/tmp/context-claude-elt-20261003')
template = (base/'template.sql').read_text()
con = duckdb.connect()
results = {}
for filename, count in [('array.json', 7), ('single.json', 6)]:
    cursor = con.execute(template.replace('{{SOURCE}}', str(base/filename)))
    assert [d[0] for d in cursor.description] == ['stored_bytes', 'native_fields', 'native_metadata']
    raw_rows = cursor.fetchall()
    source_text = (base/filename).read_text()
    rows = [tuple(json.loads(x) for x in row) for row in raw_rows]
    assert len(rows) == count, len(rows)
    native = json.loads((base/filename).read_text())
    conversations = native if isinstance(native, list) else [native]
    originals = [m for c in conversations for m in c['chat_messages']]
    for row, original in zip(rows, originals):
        stored, fields, meta = row
        assert stored == original, (stored, original)
        assert meta['source_row'] == original
        assert fields['participants'] == [] and fields['recipients'] == []
        assert fields['message_id'] == original['uuid']
        assert fields.get('sender') == original.get('sender')
        assert meta['created_at'] == original.get('created_at')
        assert meta['duckdb_template'] == 'claude_ai_export_json_v1'
        assert meta['stored_bytes_representation'] == 'duckdb_canonical_native_message_json'
        assert meta['source_byte_offsets_available'] is False
    assert rows[0][1]['body'] == 'Native human text'
    assert rows[0][1]['role'] == 'user'
    assert rows[0][1]['custom_native'] == 'retained'
    assert rows[0][2]['conversation_metadata']['custom_conversation_field'] == {'keep':True}
    assert 'chat_messages' not in rows[0][2]['conversation_metadata']
    assert rows[1][1]['body'] == 'Block one\nBlock two', rows[1][1]['body']
    assert rows[1][1]['role'] == 'assistant'
    assert rows[1][2]['content_block_count'] == 3 and rows[1][2]['nontext_block_count'] == 1
    assert rows[2][2]['attachment_count'] == 1 and rows[2][2]['file_count'] == 1
    assert rows[2][1]['attachments'] == originals[2]['attachments']
    assert rows[3][2]['nontext_block_count'] == 2
    assert rows[4][2]['created_at'] == 'invalid-native-time'
    assert rows[5][1]['role'] == 'system'
    assert sum(r[2]['text_empty'] for r in rows) == 3
    if filename == 'array.json':
        assert rows[6][1]['conversation_id'] == 'conv-2'
        assert rows[6][1]['occurred_at'] == '2026-10-01T02:00:00-04:00'
    results[filename] = {'rows':len(rows), 'empty_text_rows':3, 'stored_bytes_representation':'duckdb_canonical_native_message_json', 'source_offsets_claimed':False, 'readback':[{'uuid':r[0]['uuid'],'conversation':r[2]['conversation_id'],'sender':r[0].get('sender'),'role':r[1]['role'],'created_at':r[2]['created_at'],'nontext_blocks':r[2]['nontext_block_count'],'attachments':r[2]['attachment_count']} for r in rows]}
    (base/(filename+'.rows.json')).write_text(json.dumps(rows, ensure_ascii=False, indent=2))
for index, bad in enumerate([{'messages':[]}, [{'chat_messages':[]}, {'wrong':[]}], {'chat_messages':[None]}, '# Markdown transcript']):
    path = base/('invalid-'+str(index)+'.json')
    path.write_text(json.dumps(bad))
    try:
        con.execute(template.replace('{{SOURCE}}', str(path))).fetchall()
    except duckdb.Error:
        pass
    else:
        raise AssertionError('invalid source accepted: '+repr(bad))
results['invalid_sources_rejected'] = 4
results['duckdb_version'] = duckdb.__version__
results['source_semantics'] = 'Canonical native message JSON; exact whole original bytes retained, no source offsets or byte coverage claimed'
results['semantic_templates'] = ['Probata server/tools/parsers/ai_chat/claude_ai_export.py', 'Consignatio casebible/tools/comm_timeline_mvp/elt/elt_ai_claude_v1.sql']
(base/'verification.json').write_text(json.dumps(results, indent=2))
print(json.dumps(results, indent=2))
// The platform returns fully qualified record IDs; never reconstruct or guess one.
export function recordBelongsToTable(id, table) {
  return typeof table === 'string' && table.length > 0 &&
    typeof id === 'string' && id.startsWith(table + ':') && id.length > table.length + 1
}

export function selectedMessageExport(table, selected) {
  const ids = [...selected]
  if (!ids.length || !ids.every(id => recordBelongsToTable(id, table))) {
    throw new Error('Selection contains no verified records from this table.')
  }
  return { table, ids, title: 'Selected messages', notes: '' }
}

export function selectedMessagePrintPath(exportId) {
  if (typeof exportId !== 'string' || !/^[0-9a-f]{32}$/.test(exportId)) {
    throw new Error('Export did not return a valid identifier.')
  }
  return '/sms/print/' + encodeURIComponent(exportId)
}

// Un lote cargado desde fotos, con lo que ya tienes de cada carta (para revisar antes de agregar).
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  const batch = await first<any>(event, 'SELECT b.*, u.name AS owner FROM import_batches b JOIN users u ON u.id = b.user_id WHERE b.id = ?', id)
  if (!batch) throw createError({ statusCode: 404, statusMessage: 'Lote no encontrado' })
  const me = await currentUser(event)
  const items = await all<any>(event, `WITH dk AS (SELECT dc.name AS name, GROUP_CONCAT(d.name, ';;') AS decks
      FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.user_id = ? GROUP BY dc.name)
    SELECT ii.*, inv.free_qty AS have_free, dk.decks, c.oracle_id, c.type_line
    FROM import_items ii
    LEFT JOIN inventory inv ON inv.user_id = ? AND inv.card_name = ii.card_name
    LEFT JOIN dk ON dk.name = ii.card_name
    LEFT JOIN cards c ON c.name = ii.card_name
    WHERE ii.batch_id = ? ORDER BY CASE ii.status WHEN 'duda' THEN 0 WHEN 'no' THEN 1 ELSE 2 END, ii.pos`, batch.user_id, batch.user_id, id)
  return {
    batch: { id: batch.id, label: batch.label, status: batch.status, photos: batch.photos, note: batch.note, createdAt: batch.created_at, appliedAt: batch.applied_at, owner: batch.owner },
    canEdit: !!me && me.id === batch.user_id,
    items: items.map(i => ({
      id: i.id, pos: i.pos, photo: i.photo, raw: i.raw, name: i.card_name, status: i.status, options: parseJSON<string[]>(i.options, []),
      quantity: i.quantity, note: i.note, removed: !!i.removed, oracleId: i.oracle_id, type: i.type_line,
      haveFree: i.have_free ?? 0, decks: i.decks ? String(i.decks).split(';;') : [],
    })),
  }
})

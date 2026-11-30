# frozen_string_literal: true

# Upstream ships a SyncCompleteEvent for every provider item except Brex, and
# Syncable#broadcast_sync_complete resolves it as self.class::SyncCompleteEvent,
# so every Brex sync ended with "uninitialized constant BrexItem::SyncCompleteEvent"
# and the page never refreshed. This mirrors MercuryItem's event, guarded like
# KrakenItem's so a broadcast failure cannot fail the sync.
class BrexItem::SyncCompleteEvent
  attr_reader :brex_item

  def initialize(brex_item)
    @brex_item = brex_item
  end

  def broadcast
    brex_item.accounts.each(&:broadcast_sync_complete)
    brex_item.family.broadcast_sync_complete
  rescue StandardError => e
    Rails.logger.warn("BrexItem::SyncCompleteEvent failed for #{brex_item.id}: #{e.class}")
  end
end

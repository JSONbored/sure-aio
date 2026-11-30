# frozen_string_literal: true

# Mercury reports a transaction's status as pending, sent, cancelled, failed,
# reversed or blocked. MercuryEntry::Processor skipped only `failed`, so a
# cancelled, blocked or reversed transaction was booked as real money, and an
# entry imported while pending stayed in the ledger after Mercury later failed or
# cancelled it. The importer also replaced its stored copy only on a
# pending -> posted change, so a later status, amount or date change never
# reached the processor. And unlike SimpleFIN and Enable Banking, Mercury never
# ran the shared stale-pending cleanup.
#
# With this overlay an unsettled transaction is never booked, and its existing
# entry is removed (excluded instead when something else still references it).
# The stored copy follows every change Mercury reports, and the pending cleanup
# runs after each account's transactions are processed.
module SureAioAlphaMercuryUnsettledEntry
  UNSETTLED = %w[failed cancelled blocked reversed].freeze

  def process
    return super unless UNSETTLED.include?(data[:status].to_s)

    remove_unsettled_entry
    :skipped_unsettled
  end

  private

    def remove_unsettled_entry
      return unless account.present?

      entry = account.entries.find_by(external_id: external_id, source: "mercury")
      return unless entry

      begin
        Entry.transaction { entry.destroy! }
        Rails.logger.info("MercuryEntry::Processor - removed #{data[:status]} transaction #{external_id}")
      rescue ActiveRecord::InvalidForeignKey, ActiveRecord::RecordNotDestroyed => e
        entry.update!(excluded: true)
        Rails.logger.info("MercuryEntry::Processor - excluded #{data[:status]} transaction #{external_id} (#{e.class})")
      end
    end
end

module SureAioAlphaMercuryStoredTransactions
  TRACKED = %w[status amount postedAt note bankDescription counterpartyName].freeze

  private

    # Runs the stock fetch-and-store, then brings every stored copy up to date
    # with what Mercury just returned, whatever changed.
    def fetch_and_store_transactions(mercury_account)
      result = super
      fetched = mercury_provider.respond_to?(:sure_aio_fetched) ? mercury_provider.sure_aio_fetched(mercury_account.account_id) : nil
      return result if fetched.blank?

      by_id = fetched.each_with_object({}) { |tx, h| h[tx.with_indifferent_access[:id].to_s] = tx if tx.is_a?(Hash) }
      stored = mercury_account.raw_transactions_payload.to_a
      changed = 0
      merged = stored.map do |tx|
        current = tx.with_indifferent_access
        fresh = by_id[current[:id].to_s]
        next tx unless fresh

        fresh_access = fresh.with_indifferent_access
        if TRACKED.any? { |key| current[key] != fresh_access[key] }
          changed += 1
          fresh
        else
          tx
        end
      end
      mercury_account.upsert_mercury_transactions_snapshot!(merged) if changed.positive?
      result
    end
end

module SureAioAlphaMercuryPendingCleanup
  def process
    result = super
    account = mercury_account.current_account
    if account
      begin
        Entry.reconcile_pending_duplicates(account: account)
        Entry.auto_exclude_stale_pending(account: account)
      rescue StandardError => e
        Rails.logger.warn("MercuryAccount::Transactions::Processor - pending cleanup failed: #{e.class}")
      end
    end
    result
  end
end

Rails.application.config.to_prepare do
  unless MercuryEntry::Processor < SureAioAlphaMercuryUnsettledEntry
    MercuryEntry::Processor.prepend(SureAioAlphaMercuryUnsettledEntry)
  end
  unless MercuryItem::Importer < SureAioAlphaMercuryStoredTransactions
    MercuryItem::Importer.prepend(SureAioAlphaMercuryStoredTransactions)
  end
  unless MercuryAccount::Transactions::Processor < SureAioAlphaMercuryPendingCleanup
    MercuryAccount::Transactions::Processor.prepend(SureAioAlphaMercuryPendingCleanup)
  end
end

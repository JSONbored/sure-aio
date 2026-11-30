# frozen_string_literal: true

# MercuryItem::Syncer ignored the importer's result: an account whose details
# or transactions failed to import still ended the sync as healthy, so a
# connection that had stopped importing looked fine while its data went stale.
# BrexItem::Syncer reports the same counts as sync errors. The overlay keeps the
# importer's result and records its failures in the sync's health stats.
module SureAioAlphaMercuryImportResult
  def import_latest_mercury_data
    @sure_aio_last_import = super
  end

  def sure_aio_last_import
    @sure_aio_last_import
  end
end

module SureAioAlphaMercurySyncErrors
  def perform_sync(sync)
    result = super
    import = mercury_item.respond_to?(:sure_aio_last_import) ? mercury_item.sure_aio_last_import : nil
    if import.is_a?(Hash)
      errors = []
      failed_accounts = import[:accounts_failed].to_i
      failed_transactions = import[:transactions_failed].to_i
      if failed_accounts.positive?
        errors << { message: "#{failed_accounts} Mercury account(s) failed to import", category: "account_import_error" }
      end
      if failed_transactions.positive?
        errors << { message: "Transactions for #{failed_transactions} Mercury account(s) failed to import", category: "transaction_import_error" }
      end
      collect_health_stats(sync, errors: errors) if errors.any?
    end
    result
  end
end

Rails.application.config.to_prepare do
  MercuryItem.prepend(SureAioAlphaMercuryImportResult) unless MercuryItem < SureAioAlphaMercuryImportResult
  MercuryItem::Syncer.prepend(SureAioAlphaMercurySyncErrors) unless MercuryItem::Syncer < SureAioAlphaMercurySyncErrors
end

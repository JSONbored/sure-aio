# frozen_string_literal: true

# MercuryItem::Importer ignored the connection's `sync_start_date`: an
# account's first sync reached back at most 90 days (or 7 days before the
# account record was created), so a connection set up to import from an earlier
# date never did. Brex's importer already honours the setting. With the overlay,
# an account's first sync starts at the connection's start date when one is
# set; later syncs keep the stock incremental window.
module SureAioAlphaMercurySyncWindow
  private

    def determine_sync_start_date(mercury_account)
      start = mercury_item.sync_start_date
      if start.present? && mercury_account.raw_transactions_payload.to_a.empty?
        start.to_date.beginning_of_day
      else
        super
      end
    end
end

Rails.application.config.to_prepare do
  MercuryItem::Importer.prepend(SureAioAlphaMercurySyncWindow) unless MercuryItem::Importer < SureAioAlphaMercurySyncWindow
end

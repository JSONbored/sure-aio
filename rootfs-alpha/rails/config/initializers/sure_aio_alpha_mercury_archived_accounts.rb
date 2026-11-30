# frozen_string_literal: true

# Mercury's /accounts lists archived (closed) accounts too, and the importer
# created an unlinked record for each, so every connection with a closed account
# showed "accounts need setup" forever. With the overlay, an archived account
# that is not linked is left out of the import, and unlinked archived records
# already stored are dropped. A linked archived account is kept and keeps
# updating.
module SureAioAlphaMercuryArchivedAccounts
  def import
    result = super
    mercury_item.mercury_accounts.left_joins(:account_provider).where(account_providers: { id: nil }).find_each do |record|
      status = (record.account_status.presence || record.raw_payload.to_h.with_indifferent_access[:status]).to_s
      record.destroy if status == "archived"
    end
    result
  end

  private

    def fetch_accounts_data
      data = super
      return data unless data.is_a?(Hash) && data[:accounts].is_a?(Array)

      linked = mercury_item.mercury_accounts.joins(:account_provider).pluck(:account_id).map(&:to_s)
      data.merge(accounts: data[:accounts].reject { |account| account[:status].to_s == "archived" && !linked.include?(account[:id].to_s) })
    end
end

Rails.application.config.to_prepare do
  MercuryItem::Importer.prepend(SureAioAlphaMercuryArchivedAccounts) unless MercuryItem::Importer < SureAioAlphaMercuryArchivedAccounts
end

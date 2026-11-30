# frozen_string_literal: true

# Mercury's API lists an organization's IO credit card under GET /credit, never
# under GET /accounts, and Provider::MercuryAdapter accepted only depository
# accounts. So a Mercury credit card could neither be set up from a connection
# nor offered as a link target for an existing credit card account. The card's
# transactions come from the same GET /account/{id}/transactions as a checking
# account's; only the listing and the account type were missing.
#
# A token without credit access answers 403 on /credit, and an organization
# without a card answers an empty list: neither may fail a depository sync, so
# the credit listing is best effort and the /accounts result stands alone.
module SureAioAlphaMercuryCreditAccounts
  CREDIT_ACCOUNT_NAME = "Mercury Credit"

  def get_accounts
    result = super
    return result unless result.is_a?(Hash)

    listed = Array(result[:accounts])
    known = listed.map { |account| account[:id].to_s }
    credit = mercury_credit_accounts.reject { |account| known.include?(account[:id].to_s) }
    credit.empty? ? result : result.merge(accounts: listed + credit)
  end

  private

    def mercury_credit_accounts
      data = handle_response(self.class.get("#{@base_url}/credit", headers: auth_headers))
      Array(data.is_a?(Hash) ? data[:accounts] : nil).filter_map do |account|
        next unless account.is_a?(Hash) && account[:id].present?

        # /credit carries no name; currentBalance is negative while money is
        # owed, which MercuryAccount::Processor negates for a CreditCard.
        account.merge(
          name: account[:nickname].presence || account[:name].presence || CREDIT_ACCOUNT_NAME,
          kind: "credit",
          type: "credit"
        )
      end
    rescue StandardError => e
      Rails.logger.info("Mercury API: GET /credit skipped: #{e.class}")
      []
    end
end

module SureAioAlphaMercuryCreditAccountTypes
  def supported_account_types
    (super + %w[CreditCard]).uniq
  end
end

Rails.application.config.to_prepare do
  unless Provider::Mercury < SureAioAlphaMercuryCreditAccounts
    Provider::Mercury.prepend(SureAioAlphaMercuryCreditAccounts)
  end
  unless Provider::MercuryAdapter.singleton_class < SureAioAlphaMercuryCreditAccountTypes
    Provider::MercuryAdapter.singleton_class.prepend(SureAioAlphaMercuryCreditAccountTypes)
  end
end

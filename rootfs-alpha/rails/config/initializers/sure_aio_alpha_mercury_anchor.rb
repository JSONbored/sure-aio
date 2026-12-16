# frozen_string_literal: true

# Linked accounts are rebuilt backwards from their current valuation. Updating
# only the account cache leaves the prior valuation as the end of the series,
# purging every daily balance after it on the next sync.
module SureAioAlphaMercuryAnchor
  private

    def process_account!
      account = mercury_account.current_account
      return super unless account&.linked? && %w[Depository CreditCard].include?(account.accountable_type)

      account.with_lock do
        raise "Mercury returned no balance" if mercury_account.current_balance.nil?

        result = super
        manager = Account::CurrentBalanceManager.new(account)
        date = Date.current
        raise "Mercury anchor is in the future" if manager.current_date > date

        unless manager.has_current_anchor? && manager.current_date == date && manager.current_balance == account.balance
          # Retain the prior figure, including notes and any statement match.
          change = manager.set_current_balance(account.balance, date: date, reuse_explained_anchor: false)
          raise "Mercury balance anchor was not recorded" unless change.success? && !change.historical?
        end
        result
      end
    end
end

Rails.application.config.to_prepare do
  unless MercuryAccount::Processor < SureAioAlphaMercuryAnchor
    MercuryAccount::Processor.prepend(SureAioAlphaMercuryAnchor)
  end
end

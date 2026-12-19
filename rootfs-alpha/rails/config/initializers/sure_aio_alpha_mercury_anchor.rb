# frozen_string_literal: true

# Linked accounts are rebuilt backwards from their current valuation. Updating
# only the account cache leaves the prior valuation as the end of the series,
# purging every daily balance after it on the next sync, so each sync records
# Mercury's balance as the account's current anchor, dated today.
#
# The anchor is recorded once the sync's transactions are in. After a clean
# import a stale anchor moves forward in place: it was read part way through
# its day, so keeping it as that day's balance would turn anything Mercury
# posted later the same day into a jump in the daily balances. After a partial
# import, or when the anchor carries notes or a statement match, the prior
# figure is kept as a reconciliation instead.
module SureAioAlphaMercuryAnchor
  ANCHORED_TYPES = %w[Depository CreditCard].freeze

  def process
    @sure_aio_transactions_ok = false
    result = super
    record_balance_anchor!
    result
  end

  private

    def process_account!
      account = mercury_account.current_account
      raise "Mercury returned no balance" if anchored?(account) && mercury_account.current_balance.nil?

      super
    end

    def process_transactions
      outcome = super
      @sure_aio_transactions_ok = outcome.is_a?(Hash) && outcome[:success] == true
      outcome
    end

    def anchored?(account)
      account&.linked? && ANCHORED_TYPES.include?(account.accountable_type)
    end

    def record_balance_anchor!
      account = mercury_account.current_account
      return unless anchored?(account)

      account.with_lock do
        manager = Account::CurrentBalanceManager.new(account)
        date = Date.current
        raise "Mercury anchor is in the future" if manager.current_date > date

        unless manager.has_current_anchor? && manager.current_date == date && manager.current_balance == account.balance
          anchor = account.valuations.current_anchor.includes(:entry)
            .max_by { |valuation| [ valuation.entry.date, valuation.entry.created_at, valuation.entry.id ] }&.entry

          if anchor && anchor.date < date && @sure_aio_transactions_ok && movable_anchor?(anchor)
            anchor.update!(date: date, amount: account.balance)
          else
            change = manager.set_current_balance(account.balance, date: date, reuse_explained_anchor: false)
            raise "Mercury balance anchor was not recorded" unless change.success? && !change.historical?
          end
        end
      end
    end

    def movable_anchor?(entry)
      entry.notes.blank? && entry.reconciled_by_statement_id.blank? && entry.unreconciled?
    end
end

Rails.application.config.to_prepare do
  unless MercuryAccount::Processor < SureAioAlphaMercuryAnchor
    MercuryAccount::Processor.prepend(SureAioAlphaMercuryAnchor)
  end
end

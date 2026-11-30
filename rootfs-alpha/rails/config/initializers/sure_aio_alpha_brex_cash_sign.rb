# frozen_string_literal: true

# Sure stores an outflow as a positive amount. Brex's card ledger already reads
# that way (a purchase is positive, a payment collected from the card negative),
# but its cash ledger is the account holder's view: a dividend, a deposit or an
# incoming payment is positive and money sent out is negative. BrexEntry::Processor
# used the signed amount unchanged for both, so every cash deposit was booked as
# spending and every payment out as income. Measured on a live Brex cash account:
# each DIVIDEND and REWARDS_REDEMPTION row is positive, and outgoing PAYMENT rows
# are negative. Card amounts, and the card-payment detection that reads them,
# are unchanged.
module SureAioAlphaBrexCashSign
  private

    def amount
      value = super
      brex_account.cash? ? -value : value
    end
end

Rails.application.config.to_prepare do
  unless BrexEntry::Processor < SureAioAlphaBrexCashSign
    BrexEntry::Processor.prepend(SureAioAlphaBrexCashSign)
  end
end

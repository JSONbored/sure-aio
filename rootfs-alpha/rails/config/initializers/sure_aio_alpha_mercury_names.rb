# frozen_string_literal: true

# MercuryEntry::Processor named every transaction after its counterparty and
# made a merchant of every counterparty name. Money moving between the holder's
# own Mercury accounts (internal and treasury transfers, card payments, the
# "Mercury Checking ••1234" counterparties) therefore created merchants for the
# holder's own accounts. Credits Mercury itself issues (dispute credits, fee
# reversals, interest), whose counterparty is just "Mercury", were all named
# "Mercury". With the overlay, own-account movements get no merchant, and a
# transaction whose counterparty is Mercury itself is named by its bank
# description.
module SureAioAlphaMercuryNames
  OWN_KINDS = %w[internalTransfer treasuryTransfer].freeze
  OWN_COUNTERPARTY = /\AMercury( (Checking|Savings|Credit|Treasury|IO)\b.*)?\z/i

  private

    def name
      counterparty = data[:counterpartyName].to_s.strip
      description = data[:bankDescription].to_s.strip
      return description if counterparty.casecmp?("Mercury") && description.present?

      super
    end

    def merchant
      return nil if sure_aio_own_money_movement?

      super
    end

    def sure_aio_own_money_movement?
      OWN_KINDS.include?(data[:kind].to_s) || data[:counterpartyName].to_s.strip.match?(OWN_COUNTERPARTY)
    end
end

Rails.application.config.to_prepare do
  MercuryEntry::Processor.prepend(SureAioAlphaMercuryNames) unless MercuryEntry::Processor < SureAioAlphaMercuryNames
end

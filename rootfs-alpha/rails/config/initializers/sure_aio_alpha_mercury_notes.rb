# frozen_string_literal: true

# MercuryEntry::Processor wrote a transaction's notes as its memo joined to
# Mercury's raw `details` object, stringified as a Ruby hash. For a card
# transaction that is an internal card id ({"debitCardInfo" => {"id" => ...}});
# for an ACH or wire it is the counterparty's address and full routing and
# account numbers, copied in plain text into a field the user reads, edits,
# exports and hands to assistants. The notes keep only Mercury's memo (`note`).
module SureAioAlphaMercuryNotes
  private

    def notes
      data[:note].presence
    end
end

Rails.application.config.to_prepare do
  unless MercuryEntry::Processor < SureAioAlphaMercuryNotes
    MercuryEntry::Processor.prepend(SureAioAlphaMercuryNotes)
  end
end

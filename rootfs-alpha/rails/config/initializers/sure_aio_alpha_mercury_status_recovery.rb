# frozen_string_literal: true

# MercuryItem::Importer marks an item requires_update when Mercury rejects its
# credentials, but nothing marks it good again: BrexItem's importer and
# KrakenItem's syncer do, Mercury's does not. A connection whose token was
# replaced therefore kept showing "requires update" after every successful sync.
# Once the importer has fetched the accounts (an auth failure raises before
# that, any other fetch failure returns an :error), the credentials work.
module SureAioAlphaMercuryStatusRecovery
  def import
    result = super
    if result.is_a?(Hash) && !result.key?(:error) && mercury_item.requires_update?
      mercury_item.update!(status: :good)
    end
    result
  end
end

Rails.application.config.to_prepare do
  unless MercuryItem::Importer < SureAioAlphaMercuryStatusRecovery
    MercuryItem::Importer.prepend(SureAioAlphaMercuryStatusRecovery)
  end
end

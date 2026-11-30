# frozen_string_literal: true

# Provider::Mercury#get_account_transactions made one request, and Mercury
# returns at most a page of transactions per request (with the window's
# `total`), so any window larger than one page silently lost transactions. With
# no offset or limit asked for, the overlay pages through the whole window. It
# also keeps what it fetched per account, so the importer can refresh its stored
# copies (mercury-unsettled-transactions).
module SureAioAlphaMercuryPagination
  PAGE_SIZE = 500
  MAX_PAGES = 200

  def get_account_transactions(account_id, start_date: nil, end_date: nil, offset: nil, limit: nil)
    unless offset.nil? && limit.nil?
      return super
    end

    collected = []
    total = nil
    MAX_PAGES.times do |page|
      result = super(account_id, start_date: start_date, end_date: end_date, offset: page * PAGE_SIZE, limit: PAGE_SIZE)
      batch = Array(result.is_a?(Hash) ? result[:transactions] : nil)
      total ||= result[:total] if result.is_a?(Hash)
      collected.concat(batch)
      break if batch.size < PAGE_SIZE
      break if total && collected.size >= total.to_i
    end
    (@sure_aio_fetched ||= {})[account_id.to_s] = collected
    { transactions: collected, total: total || collected.size }
  end

  def sure_aio_fetched(account_id)
    (@sure_aio_fetched || {})[account_id.to_s]
  end
end

Rails.application.config.to_prepare do
  Provider::Mercury.prepend(SureAioAlphaMercuryPagination) unless Provider::Mercury < SureAioAlphaMercuryPagination
end

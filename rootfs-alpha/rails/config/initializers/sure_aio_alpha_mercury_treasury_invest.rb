# frozen_string_literal: true

# Mercury lists Treasury accounts only at GET /treasury and Mercury Invest
# accounts only at GET /invest; neither appears in GET /accounts, so Sure could
# link neither. A Treasury account's ledger (dividends, fees, deposits,
# withdrawals, valuation changes, fund orders, credits and amendments) comes
# from GET /treasury/{id}/transactions in its own shape, while
# GET /account/{id}/transactions returns only its transfers. Measured against
# statement-reconciled history, every ledger entry type is a real change of the
# account's value, and its amount uses Mercury's usual sign (money in positive).
#
# With the overlay, both kinds are listed (best effort: a token without access
# answers 403 and the depository listing stands alone). A Treasury account
# imports its ledger in Mercury's standard transaction shape, so the stock
# processor books it like any other account. An Invest account syncs its balance.
# Treasury links as a depository account and Invest as an investment account.
module SureAioAlphaMercuryTreasuryInvest
  TREASURY_NAME = "Mercury Treasury"
  INVEST_NAME = "Mercury Invest"
  LEDGER_PAGE = 500
  LEDGER_MAX_PAGES = 100

  def get_accounts
    result = super
    return result unless result.is_a?(Hash)

    listed = Array(result[:accounts])
    known = listed.map { |account| account[:id].to_s }
    extra = sure_aio_side_accounts.reject { |account| known.include?(account[:id].to_s) }
    extra.empty? ? result : result.merge(accounts: listed + extra)
  end

  def get_account_transactions(account_id, start_date: nil, end_date: nil, offset: nil, limit: nil)
    id = account_id.to_s
    if sure_aio_list("/treasury").any? { |account| account[:id].to_s == id }
      transactions = sure_aio_treasury_ledger(id, start_date, end_date)
    elsif sure_aio_list("/invest").any? { |account| account[:id].to_s == id }
      transactions = []
    else
      return super
    end
    page = transactions.drop(offset || 0)
    page = page.take(limit) if limit
    { transactions: page, total: transactions.size }
  end

  private

    def sure_aio_side_accounts
      treasury = sure_aio_list("/treasury").map do |account|
        account.merge(name: account[:nickname].presence || account[:name].presence || TREASURY_NAME, kind: "treasury", type: "treasury")
      end
      invest = sure_aio_list("/invest").map do |account|
        account.merge(name: account[:nickname].presence || account[:name].presence || INVEST_NAME, kind: "investment", type: "investment")
      end
      # Mercury Personal's investment account appears under both /invest and
      # /treasury with one id. It is an Invest account (Mercury offers Treasury
      # to businesses), so an id listed by both is listed once, as Invest; its
      # transactions still come from the ledger /treasury exposes for it.
      (invest + treasury).uniq { |account| account[:id].to_s }
    end

    def sure_aio_list(path)
      @sure_aio_lists ||= {}
      @sure_aio_lists[path] ||= begin
        data = handle_response(self.class.get("#{@base_url}#{path}", headers: auth_headers))
        Array(data.is_a?(Hash) ? data[:accounts] : nil).select { |account| account.is_a?(Hash) && account[:id].present? }
      rescue StandardError => e
        Rails.logger.info("Mercury API: GET #{path} skipped: #{e.class}")
        []
      end
    end

    def sure_aio_treasury_ledger(treasury_id, start_date, end_date)
      from = start_date&.to_date
      to = end_date&.to_date
      entries = []
      cursor = nil
      LEDGER_MAX_PAGES.times do
        query = { limit: LEDGER_PAGE }
        query[:cursor] = cursor if cursor.present?
        path = "/treasury/#{ERB::Util.url_encode(treasury_id)}/transactions?#{URI.encode_www_form(query)}"
        data = handle_response(self.class.get("#{@base_url}#{path}", headers: auth_headers))
        page = Array(data.is_a?(Hash) ? data[:transactions] : nil)
        entries.concat(page)
        raw_cursor = data.is_a?(Hash) ? data[:cursor] : nil
        cursor = raw_cursor.is_a?(Hash) ? (raw_cursor[:next] || raw_cursor[:nextPage]) : raw_cursor
        break if cursor.blank? || page.empty?
      end
      entries.filter_map do |entry|
        day = (Date.parse(entry[:canonicalDay].to_s) rescue nil)
        next unless entry[:id].present? && day
        next if from && day < from
        next if to && day > to

        description = entry[:description].to_s.strip.presence || entry[:type].to_s.underscore.humanize
        {
          id: entry[:id],
          amount: entry[:amount],
          status: "sent",
          postedAt: day.iso8601,
          createdAt: day.iso8601,
          bankDescription: description,
          counterpartyName: nil,
          kind: "treasury:#{entry[:type]}",
          note: nil
        }
      end
    end
end

module SureAioAlphaMercuryInvestAccountType
  def supported_account_types
    (super + %w[Investment]).uniq
  end
end

Rails.application.config.to_prepare do
  unless Provider::Mercury < SureAioAlphaMercuryTreasuryInvest
    Provider::Mercury.prepend(SureAioAlphaMercuryTreasuryInvest)
  end
  unless Provider::MercuryAdapter.singleton_class < SureAioAlphaMercuryInvestAccountType
    Provider::MercuryAdapter.singleton_class.prepend(SureAioAlphaMercuryInvestAccountType)
  end
end

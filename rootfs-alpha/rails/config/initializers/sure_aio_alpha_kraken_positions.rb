# frozen_string_literal: true

# Kraken omits zero balances from the priced assets list. A second sync on
# the same day as a sale can therefore leave that morning's position in place.
module SureAioAlphaKrakenPositions
  private

    def infer_pair_symbols(pair, trade)
      base, quote = super
      # Keep metadata authoritative. Fix the literal separator left behind
      # by the suffix fallback, e.g. PAXG/USDC becoming PAXG/ and USDC.
      return [ base, quote ] unless base.to_s.end_with?("/") && pair == "#{base}#{quote}"
      return [ base, quote ] unless pair.match?(%r{\A[A-Z0-9]+/[A-Z0-9]+\z})

      normalizer = KrakenAccount::AssetNormalizer.new(kraken_account.raw_payload&.dig("asset_metadata") || {})
      [ normalizer.normalize(base.delete_suffix("/"))[:symbol], quote ]
    end

    def process_trades
      result = super
      reconcile_closed_spot_sales
      result
    end

    def reconcile_closed_spot_sales
      snapshot = kraken_account.raw_payload
      history = kraken_account.raw_transactions_payload
      return unless snapshot.is_a?(Hash) && history.is_a?(Hash)
      return unless snapshot["balances"].is_a?(Hash) && snapshot["assets"].is_a?(Array)
      return unless history["ledgers"].is_a?(Hash)

      return unless snapshot["assets"].all? { |asset| asset.is_a?(Hash) && asset["symbol"].present? }
      return unless history["ledgers"].values.all? { |row| row.is_a?(Hash) && row["asset"].present? }

      cutoff = Time.iso8601(snapshot.fetch("fetched_at").to_s)
      today = Date.current
      return unless cutoff.in_time_zone.to_date == today

      provider = kraken_account.account_provider
      account = kraken_account.current_account
      return unless provider && account&.accountable_type == "Crypto"

      resolver = KrakenAccount::SecurityResolver
      balances = snapshot["balances"].group_by { |symbol, _| resolver.canonical_asset(symbol) }
      candidates = balances.filter_map do |symbol, variants|
        next if symbol.blank? || KrakenAccount::FIAT_CURRENCIES.include?(symbol)
        next unless variants.all? { |_, position| kraken_explicit_zero?(position) }
        next if snapshot["assets"].any? { |a| resolver.canonical_asset(a.fetch("symbol")) == symbol }

        symbol
      end
      return if candidates.empty?

      ledger = history["ledgers"].values.group_by { |row| resolver.canonical_asset(row.fetch("asset")) }
      account.holdings.where(date: today, account_provider_id: provider.id).where("qty > 0").includes(:security).each do |holding|
        symbol = holding.security.ticker.to_s.delete_prefix("CRYPTO:")
        next unless candidates.include?(symbol) && holding.security.ticker == "CRYPTO:#{symbol}"
        next unless holding.external_id == "kraken_#{symbol}_spot_#{today}"

        rows = ledger.fetch(symbol, [])
        sale = rows.max_by { |row| BigDecimal(row.fetch("time").to_s) }
        next unless sale && sale["type"] == "trade" && sale["subtype"] == "tradespot"
        next unless sale["refid"].present? && kraken_explicit_zero?(sale) && BigDecimal(sale.fetch("fee").to_s).zero?
        next unless rows.count { |row| BigDecimal(row.fetch("time").to_s) == BigDecimal(sale["time"].to_s) } == 1

        time = Time.at(BigDecimal(sale.fetch("time").to_s))
        next unless time <= cutoff && time.in_time_zone.to_date == today
        next unless kraken_account.persisted? && !kraken_account.changed?
        next unless holding.account_id == account.id

        holding.with_lock do
          next if holding.security_locked? || holding.updated_at > cutoff || holding.account_id != account.id
          next unless kraken_account.class.where(id: kraken_account.id, updated_at: kraken_account.updated_at).exists?
          next unless holding.account_provider_id == provider.id && holding.date == today
          next unless holding.external_id == "kraken_#{symbol}_spot_#{today}" && holding.qty.positive?
          next unless holding.security.ticker == "CRYPTO:#{symbol}" && holding.qty == -BigDecimal(sale.fetch("amount").to_s)

          trades = account.entries.where(date: today, source: "kraken", entryable_type: "Trade",
                                         external_id: "kraken_trade_#{sale.fetch('refid')}").limit(2).to_a
          next unless trades.one? && !trades.first.excluded?
          trade = trades.first.entryable
          next unless trade.security_id == holding.security_id && trade.qty == -holding.qty

          holding.update!(qty: 0, amount: 0)
        end
      end
    rescue ArgumentError, KeyError, TypeError
      Rails.logger.warn("Kraken sold position reconciliation skipped due to incomplete provider data")
    end

    def kraken_explicit_zero?(row)
      row.is_a?(Hash) && row["balance"].present? && BigDecimal(row["balance"].to_s).zero?
    end
end

Rails.application.config.to_prepare do
  if defined?(KrakenAccount::Processor) && !(KrakenAccount::Processor < SureAioAlphaKrakenPositions)
    KrakenAccount::Processor.prepend(SureAioAlphaKrakenPositions)
  end
end
